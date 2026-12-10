#include <algorithm>
#include <charconv>
#include <nlohmann/json.hpp>
#include <set>
#include <stdexcept>
#include <unordered_map>

#include "smartshield/ir_builder.hpp"

namespace smartshield {
namespace {
using json = nlohmann::json;

std::string str_or(const json& node, const char* key,
                   const std::string& fallback = "") {
  if (!node.is_object() || !node.contains(key)) return fallback;
  const auto& v = node.at(key);
  return v.is_string() ? v.get<std::string>() : fallback;
}

bool bool_or(const json& node, const char* key, bool fallback = false) {
  if (!node.is_object() || !node.contains(key)) return fallback;
  const auto& v = node.at(key);
  return v.is_boolean() ? v.get<bool>() : fallback;
}

long long int_or(const json& node, const char* key, long long fallback = 0) {
  if (!node.is_object() || !node.contains(key)) return fallback;
  const auto& v = node.at(key);
  return v.is_number_integer() ? v.get<long long>() : fallback;
}

const json* obj_or(const json& node, const char* key) {
  if (!node.is_object() || !node.contains(key)) return nullptr;
  const auto& v = node.at(key);
  return v.is_object() ? &v : nullptr;
}

const json* arr_or(const json& node, const char* key) {
  if (!node.is_object() || !node.contains(key)) return nullptr;
  const auto& v = node.at(key);
  return v.is_array() ? &v : nullptr;
}

std::vector<std::string> str_vec_or(const json& node, const char* key) {
  std::vector<std::string> out;
  const auto* arr = arr_or(node, key);
  if (!arr) return out;
  for (const auto& item : *arr) {
    if (item.is_string()) out.push_back(item.get<std::string>());
  }
  return out;
}

bool is_builtin_type_id(const std::string& t) {
  static const std::vector<std::string> prefixes = {
      "t_function_sha3_",       "t_function_keccak256_",
      "t_function_sha256_",     "t_function_ripemd160_",
      "t_function_blockhash_",  "t_function_ecrecover_",
      "t_function_addmod_",     "t_function_mulmod_",
      "t_function_gasleft_",    "t_function_abi",
      "t_function_require_",    "t_function_assert_",
      "t_function_revert_",     "t_function_selfdestruct_",
      "t_function_suicide_",    "t_function_log",
  };
  for (const auto& p : prefixes)
    if (t.rfind(p, 0) == 0) return true;
  return false;
}

bool is_call_option_wrapper(const Expression& callee) {
  if (callee.kind != ExpressionKind::call || callee.children.empty())
    return false;
  const auto& inner = callee.children.front();
  if (inner.kind != ExpressionKind::member || inner.children.empty())
    return false;
  if (callee.type_identifier.rfind("t_function_setvalue_", 0) == 0 ||
      callee.type_identifier.rfind("t_function_setgas_", 0) == 0)
    return true;
  // Fallback for syntax-only ASTs with .call.value(x)() / .call.gas(g)()
  if ((inner.name == "value" || inner.name == "gas") &&
      callee.children.size() == 2) {
    const auto& base = inner.children.front();
    if (base.kind == ExpressionKind::member &&
        (base.name == "call" || base.name == "delegatecall" ||
         base.name == "staticcall" || base.name == "value" ||
         base.name == "gas"))
      return true;
  }
  return false;
}

int count_placeholders(const json& node) {
  if (!node.is_object()) return 0;
  const auto type = str_or(node, "nodeType");
  if (type == "PlaceholderStatement") return 1;
  int total = 0;
  if (const auto* stmts = arr_or(node, "statements"))
    for (const auto& s : *stmts) total += count_placeholders(s);
  if (const auto* tb = obj_or(node, "trueBody"))
    total += count_placeholders(*tb);
  if (const auto* fb = obj_or(node, "falseBody"))
    total += count_placeholders(*fb);
  return total;
}

bool is_simple_modifier_arg(const json& node) {
  if (!node.is_object()) return false;
  const auto type = str_or(node, "nodeType");
  if (type == "Identifier" || type == "Literal" ||
      type == "ElementaryTypeNameExpression")
    return true;
  if (type == "MemberAccess") {
    const auto* sub = obj_or(node, "expression");
    return sub && is_simple_modifier_arg(*sub);
  }
  if (type == "IndexAccess") {
    const auto* base = obj_or(node, "baseExpression");
    const auto* idx = obj_or(node, "indexExpression");
    return base && is_simple_modifier_arg(*base) &&
           (!idx || is_simple_modifier_arg(*idx));
  }
  return false;
}

struct AstContractRef {
  const json* node{nullptr};
  std::string file;
  std::string name;
  std::string kind;
  long long ast_id{0};
};

// The parser-only AST has no reliable referencedDeclaration or stateVariable
// flag. Resolve direct declarations lexically when untyped, and defensively
// handle null/optional fields across solc 0.4.x-0.8.x.
class Builder {
 public:
  Builder(const std::string& source, const std::string& file)
      : source_(source), file_(file) {
    line_starts_.push_back(0);
    for (std::size_t i = 0; i < source.size(); ++i)
      if (source[i] == '\n') line_starts_.push_back(i + 1);
  }

  Program build(const json& output) {
    if (const auto* errs = arr_or(output, "errors"))
      for (const auto& error : *errs)
        if (str_or(error, "severity") == "error")
          throw std::runtime_error("Cannot build IR from compiler errors");
    const auto* sources = obj_or(output, "sources");
    if (!sources || !sources->contains(file_))
      throw std::runtime_error(
          "Requested source is missing from compiler output");
    const auto& entry = sources->at(file_);
    const auto* root_ast = obj_or(entry, "ast");
    if (!root_ast || str_or(*root_ast, "nodeType") != "SourceUnit")
      throw std::runtime_error("Requested source has no SourceUnit AST");
    program_.typed = root_ast->contains("exportedSymbols") &&
                     !root_ast->at("exportedSymbols").is_null();

    // Index all ContractDefinitions across compiled sources for inheritance.
    for (const auto& [src_file, src_obj] : sources->items()) {
      const auto* ast = obj_or(src_obj, "ast");
      if (!ast) continue;
      const auto* nodes = arr_or(*ast, "nodes");
      if (!nodes) continue;
      for (const auto& n : *nodes) {
        if (str_or(n, "nodeType") == "ContractDefinition") {
          const auto ast_id = int_or(n, "id", 0);
          AstContractRef ref{&n, src_file, str_or(n, "name"),
                             str_or(n, "contractKind", "contract"), ast_id};
          if (ast_id != 0) ast_contracts_[ast_id] = ref;
          if (!ref.name.empty()) ast_contracts_by_name_[ref.name] = ref;
        }
      }
    }

    const auto* root_nodes = arr_or(*root_ast, "nodes");
    if (!root_nodes) return std::move(program_);
    for (const auto& node : *root_nodes) {
      const auto nt = str_or(node, "nodeType");
      if (nt == "ContractDefinition")
        program_.contracts.push_back(contract(node));
      else if (nt != "PragmaDirective" && nt != "ImportDirective")
        note(no_id, location(node),
             "Source-level " + (nt.empty() ? std::string("unknown") : nt) +
                 " is unsupported");
    }
    return std::move(program_);
  }

 private:
  struct Binding {
    IrId id;
    VariableKind kind;
  };
  struct PendingModifier {
    ModifierApplication* app{nullptr};
    const json* def_node{nullptr};
    std::string source_file;
    std::vector<std::pair<long long, const json*>> param_subs;
    int step_index{-1};
  };

  const std::string& source_;
  const std::string& file_;
  std::vector<std::size_t> line_starts_;
  std::vector<std::unordered_map<std::string, Binding>> scopes_;
  std::unordered_map<std::string, bool> function_names_;
  std::unordered_map<long long, Binding> declaration_bindings_;
  std::unordered_map<IrId, VariableKind> variable_kinds_;
  std::unordered_map<long long, AstContractRef> ast_contracts_;
  std::unordered_map<std::string, AstContractRef> ast_contracts_by_name_;
  std::unordered_map<long long, const json*> modifier_arg_subs_;
  Program program_;
  IrId next_id_{1};
  IrId function_id_{no_id};
  std::string current_location_file_;

  SourceLocation location(const json& node) const {
    SourceLocation loc;
    const std::string& loc_file =
        current_location_file_.empty() ? file_ : current_location_file_;
    loc.file = loc_file;
    if (!node.is_object()) return loc;
    const auto src = str_or(node, "src");
    if (src.empty()) return loc;
    const auto first = src.find(':');
    const auto second =
        first == std::string::npos ? first : src.find(':', first + 1);
    if (second == std::string::npos) return loc;
    const auto offset =
        std::from_chars(src.data(), src.data() + first, loc.offset);
    const auto length = std::from_chars(src.data() + first + 1,
                                        src.data() + second, loc.length);
    if (loc_file != file_) {
      // Offsets only map to primary source buffer when file matches.
      if (offset.ec == std::errc{} && offset.ptr == src.data() + first &&
          length.ec == std::errc{} && length.ptr == src.data() + second) {
        loc.available = false;
      }
      return loc;
    }
    if (offset.ec != std::errc{} || offset.ptr != src.data() + first ||
        length.ec != std::errc{} || length.ptr != src.data() + second ||
        loc.offset > source_.size() || loc.length > source_.size() - loc.offset)
      return loc;
    const auto line =
        std::upper_bound(line_starts_.begin(), line_starts_.end(), loc.offset);
    loc.line = static_cast<int>(line - line_starts_.begin());
    loc.column = static_cast<int>(loc.offset - *(line - 1)) + 1;
    loc.available = true;
    return loc;
  }

  void note(IrId id, const SourceLocation& loc, const std::string& message) {
    program_.limitations.push_back({id, loc, message});
  }

  std::string text(const SourceLocation& loc) const {
    return loc.available && loc.file == file_
               ? source_.substr(loc.offset, loc.length)
               : "";
  }

  std::optional<Binding> lookup(const std::string& name) const {
    for (auto it = scopes_.rbegin(); it != scopes_.rend(); ++it) {
      const auto found = it->find(name);
      if (found != it->end()) return found->second;
    }
    return std::nullopt;
  }

  Variable variable(const json& node, VariableKind kind,
                    const std::string& declaring_contract = "") {
    Variable v;
    v.id = next_id_++;
    v.name = str_or(node, "name");
    v.kind = kind;
    v.location = location(node);
    v.storage = str_or(node, "storageLocation", "default");
    v.declaring_contract = declaring_contract;
    if (const auto* tn = obj_or(node, "typeName"))
      v.type = text(location(*tn));
    else if (const auto* td = obj_or(node, "typeDescriptions"))
      v.type = str_or(*td, "typeString");
    if (!v.name.empty() && !scopes_.empty())
      scopes_.back()[v.name] = {v.id, kind};
    const auto ast_id = int_or(node, "id", 0);
    if (ast_id != 0) declaration_bindings_[ast_id] = {v.id, kind};
    variable_kinds_[v.id] = kind;
    if (v.storage == "storage" && kind != VariableKind::state)
      note(v.id, v.location, "Storage alias is not resolved");
    return v;
  }

  Expression expression(const json& node) {
    Expression e;
    e.id = next_id_++;
    if (!node.is_object()) return e;  // Preserve empty tuple positions / null.
    const auto type = str_or(node, "nodeType");
    if (type == "Identifier" && !modifier_arg_subs_.empty()) {
      const auto ref = int_or(node, "referencedDeclaration", 0);
      if (ref != 0 && modifier_arg_subs_.contains(ref)) {
        return expression(*modifier_arg_subs_.at(ref));
      }
    }
    e.location = location(node);
    e.text = text(e.location);
    e.op = str_or(node, "operator");
    if (const auto* td = obj_or(node, "typeDescriptions"))
      e.type_identifier = str_or(*td, "typeIdentifier");
    e.conversion = str_or(node, "kind") == "typeConversion";
    e.prefix = bool_or(node, "prefix", true);
    e.resolution = Resolution::syntax_only;

    auto child_field = [&](const char* key) -> bool {
      if (node.contains(key) && node.at(key).is_object()) {
        e.children.push_back(expression(node.at(key)));
        return true;
      }
      if (node.contains(key) && node.at(key).is_null()) {
        e.children.push_back(expression(json()));
        return true;
      }
      return false;
    };

    if (type == "Identifier") {
      e.kind = ExpressionKind::identifier;
      e.name = str_or(node, "name");
      std::optional<Binding> binding;
      const auto ref = int_or(node, "referencedDeclaration", 0);
      if (program_.typed) {
        if (ref != 0 && declaration_bindings_.contains(ref))
          binding = declaration_bindings_.at(ref);
      } else {
        binding = lookup(e.name);
      }
      if (binding) {
        e.variable = binding->id;
        e.resolution = Resolution::resolved;
      } else {
        e.resolution = Resolution::unresolved;
        if (e.name == "now") {
          e.kind = ExpressionKind::builtin;
          e.name = "block.timestamp";
        }
      }
    } else if (type == "Literal") {
      e.kind = ExpressionKind::literal;
      e.name = str_or(node, "value");
      if (e.name.empty()) e.name = str_or(node, "hexValue");
    } else if (type == "MemberAccess") {
      e.kind = ExpressionKind::member;
      e.name = str_or(node, "memberName");
      if (!child_field("expression")) {
        e.resolution = Resolution::unsupported;
        note(e.id, e.location, "Malformed MemberAccess without expression");
        return e;
      }
      const auto& base = e.children.front();
      if (base.kind == ExpressionKind::identifier && base.variable == no_id &&
          ((base.name == "tx" && e.name == "origin") ||
           (base.name == "msg" && (e.name == "sender" || e.name == "value")) ||
           (base.name == "block" &&
            (e.name == "timestamp" || e.name == "number")))) {
        e.kind = ExpressionKind::builtin;
        e.name = base.name + "." + e.name;
      }
    } else if (type == "IndexAccess") {
      e.kind = ExpressionKind::index;
      if (!child_field("baseExpression") || !child_field("indexExpression")) {
        e.resolution = Resolution::unsupported;
        note(e.id, e.location, "Malformed IndexAccess");
      }
    } else if (type == "BinaryOperation" || type == "Assignment") {
      const bool assignment = type == "Assignment";
      e.kind = assignment ? ExpressionKind::assignment : ExpressionKind::binary;
      const char* lk = assignment ? "leftHandSide" : "leftExpression";
      const char* rk = assignment ? "rightHandSide" : "rightExpression";
      if (!child_field(lk) || !child_field(rk)) {
        e.resolution = Resolution::unsupported;
        note(e.id, e.location, "Malformed " + type);
      } else if (e.op == "&&" || e.op == "||") {
        note(e.id, e.location,
             "Short-circuit operands are preserved for CFG lowering");
      }
    } else if (type == "UnaryOperation") {
      e.kind = ExpressionKind::unary;
      if (!child_field("subExpression")) {
        e.resolution = Resolution::unsupported;
        note(e.id, e.location, "Malformed UnaryOperation");
      }
    } else if (type == "FunctionCall" || type == "FunctionCallOptions") {
      const bool options = type == "FunctionCallOptions";
      e.kind = options ? ExpressionKind::call_options : ExpressionKind::call;
      if (!child_field("expression")) {
        e.resolution = Resolution::unsupported;
        note(e.id, e.location, "Malformed " + type);
      } else {
        const auto* args = arr_or(node, options ? "options" : "arguments");
        if (args)
          for (const auto& arg : *args) e.children.push_back(expression(arg));
        e.names = str_vec_or(node, "names");
      }
    } else if (type == "TupleExpression") {
      e.kind = ExpressionKind::tuple;
      if (const auto* comps = arr_or(node, "components"))
        for (const auto& item : *comps) e.children.push_back(expression(item));
    } else if (type == "ElementaryTypeNameExpression") {
      e.kind = ExpressionKind::type;
    } else {
      e.resolution = Resolution::unsupported;
      note(e.id, e.location,
           "Unsupported expression: " +
               (type.empty() ? std::string("unknown") : type));
    }
    if (!e.location.available && current_location_file_ == file_)
      note(e.id, e.location, "Expression source range is unavailable");
    return e;
  }

  void collect_call(const Expression& e, Statement& s,
                    const std::unordered_map<IrId, long long>& ast_refs,
                    const std::unordered_map<long long, IrId>& fn_ids,
                    const std::unordered_map<std::string, IrId>& fn_names_map) {
    if (e.children.empty()) return;
    const Expression* callee = &e.children.at(0);
    Call call;
    call.id = next_id_++;
    call.expression = e.id;
    call.statement = s.id;
    call.function = function_id_;
    call.location = e.location;
    call.resolution = Resolution::syntax_only;

    if (callee->kind == ExpressionKind::call_options &&
        !callee->children.empty()) {
      for (std::size_t i = 0;
           i < callee->names.size() && i + 1 < callee->children.size(); ++i) {
        if (callee->names[i] == "value")
          call.value = callee->children[i + 1].id;
        collect_facts(callee->children[i + 1], s, ast_refs, fn_ids,
                      fn_names_map);
      }
      callee = &callee->children.at(0);
    }

    // Unwrap pre-0.6.2 .call.value(amt)() / .call.gas(g)() options chain.
    while (is_call_option_wrapper(*callee)) {
      const auto& member = callee->children.at(0);
      if (member.name == "value" && callee->children.size() > 1)
        call.value = callee->children[1].id;
      for (std::size_t i = 1; i < callee->children.size(); ++i)
        collect_facts(callee->children[i], s, ast_refs, fn_ids, fn_names_map);
      callee = &member.children.at(0);
    }

    call.name = callee->name;
    call.target = callee->id;
    for (std::size_t i = 1; i < e.children.size(); ++i)
      call.arguments.push_back(e.children[i].id);

    if (e.conversion || callee->kind == ExpressionKind::type) {
      call.kind = CallKind::conversion;
    } else if (callee->kind == ExpressionKind::member &&
               !callee->children.empty()) {
      const auto& base = callee->children.at(0);
      call.target = base.id;
      if (base.kind == ExpressionKind::identifier && base.name == "super") {
        call.is_super = true;
        call.kind = CallKind::internal;
        call.resolution = Resolution::unresolved;
        note(call.id, call.location, "super dispatch target is unresolved");
      } else if (call.name == "call") {
        call.kind = CallKind::low_level;
      } else if (call.name == "transfer") {
        call.kind = CallKind::transfer;
      } else if (call.name == "send") {
        call.kind = CallKind::send;
      } else if (call.name == "delegatecall") {
        call.kind = CallKind::delegatecall;
      } else if (call.name == "staticcall") {
        call.kind = CallKind::staticcall;
      } else {
        call.kind = CallKind::external_member;
      }
      if ((call.kind == CallKind::transfer || call.kind == CallKind::send) &&
          !call.arguments.empty())
        call.value = call.arguments.front();
      if (!call.is_super)
        note(call.id, call.location,
             "Member call classification is syntactic; receiver type and "
             "target are unresolved");
    } else if (callee->kind == ExpressionKind::identifier &&
               !lookup(call.name) && !function_names_.contains(call.name) &&
               (call.name == "require" || call.name == "assert" ||
                call.name == "revert" || call.name == "selfdestruct" ||
                call.name == "suicide" || call.name == "keccak256" ||
                call.name == "sha3" || call.name == "sha256" ||
                call.name == "blockhash" || call.name == "ecrecover" ||
                call.name == "addmod" || call.name == "mulmod" ||
                call.name == "gasleft")) {
      call.kind = CallKind::builtin;
    } else {
      call.kind = function_names_.contains(call.name) && !lookup(call.name)
                      ? CallKind::internal
                      : CallKind::unknown;
      call.resolution = Resolution::unresolved;
      note(call.id, call.location,
           "Callee resolution needs typed AST linkage");
    }

    if (program_.typed && !e.conversion && !call.is_super) {
      const auto& t = callee->type_identifier;
      if (t.rfind("t_function_barecall_", 0) == 0)
        call.kind = CallKind::low_level;
      else if (t.rfind("t_function_baredelegatecall_", 0) == 0)
        call.kind = CallKind::delegatecall;
      else if (t.rfind("t_function_barestaticcall_", 0) == 0)
        call.kind = CallKind::staticcall;
      else if (t.rfind("t_function_transfer_", 0) == 0)
        call.kind = CallKind::transfer;
      else if (t.rfind("t_function_send_", 0) == 0)
        call.kind = CallKind::send;
      else if (t.rfind("t_function_external_", 0) == 0)
        call.kind = CallKind::external_member;
      else if (t.rfind("t_function_event_", 0) == 0 || is_builtin_type_id(t))
        call.kind = CallKind::builtin;
      else if (call.kind != CallKind::builtin &&
               call.kind != CallKind::conversion) {
        call.kind = CallKind::internal;
        if (ast_refs.contains(callee->id)) {
          long long ast_ref = ast_refs.at(callee->id);
          if (fn_ids.contains(ast_ref)) call.callee_declaration = fn_ids.at(ast_ref);
        }
        if (call.callee_declaration == no_id &&
            fn_names_map.contains(call.name)) {
          call.callee_declaration = fn_names_map.at(call.name);
        }
      }
      call.resolution =
          (call.kind == CallKind::internal && call.callee_declaration == no_id)
              ? Resolution::unresolved
              : Resolution::resolved;
    }
    s.calls.push_back(std::move(call));

    // Recurse into receiver base + arguments (skipping unwrapped option chain).
    if (callee->kind == ExpressionKind::member && !callee->children.empty())
      collect_facts(callee->children.at(0), s, ast_refs, fn_ids, fn_names_map);
    else if (callee->kind != ExpressionKind::identifier &&
             callee->kind != ExpressionKind::type)
      collect_facts(*callee, s, ast_refs, fn_ids, fn_names_map);
    for (std::size_t i = 1; i < e.children.size(); ++i)
      collect_facts(e.children[i], s, ast_refs, fn_ids, fn_names_map);
  }

  // One access for the full path (balances[key]), not another for its base.
  void collect_access(const Expression& e, Statement& s, AccessKind action,
                      bool inspect_path,
                      const std::unordered_map<IrId, long long>& ast_refs,
                      const std::unordered_map<long long, IrId>& fn_ids,
                      const std::unordered_map<std::string, IrId>& fn_names) {
    const Expression* base = &e;
    std::vector<IrId> keys;
    while ((base->kind == ExpressionKind::index ||
            base->kind == ExpressionKind::member) &&
           !base->children.empty()) {
      if (base->kind == ExpressionKind::index && base->children.size() > 1) {
        keys.push_back(base->children[1].id);
        if (inspect_path)
          collect_facts(base->children[1], s, ast_refs, fn_ids, fn_names);
      }
      base = &base->children[0];
    }
    if (base->kind != ExpressionKind::identifier) {
      if (inspect_path) collect_facts(*base, s, ast_refs, fn_ids, fn_names);
      return;
    }
    if (!variable_kinds_.contains(base->variable) ||
        variable_kinds_.at(base->variable) != VariableKind::state)
      return;
    std::reverse(keys.begin(), keys.end());
    s.state_accesses.push_back({next_id_++, base->variable, e.id, s.id,
                                function_id_, action, keys, e.location});
  }

  void collect_facts(const Expression& e, Statement& s,
                     const std::unordered_map<IrId, long long>& ast_refs,
                     const std::unordered_map<long long, IrId>& fn_ids,
                     const std::unordered_map<std::string, IrId>& fn_names) {
    if (e.kind == ExpressionKind::assignment) {
      if (e.children.size() < 2) return;
      const auto& lhs = e.children.at(0);
      if (lhs.kind == ExpressionKind::tuple) {
        note(e.id, e.location,
             "Tuple assignment storage effects are unsupported");
      } else {
        if (e.op != "=")
          collect_access(lhs, s, AccessKind::read, true, ast_refs, fn_ids,
                         fn_names);
        collect_access(lhs, s, AccessKind::write, e.op == "=", ast_refs,
                       fn_ids, fn_names);
      }
      collect_facts(e.children.at(1), s, ast_refs, fn_ids, fn_names);
      return;
    }
    if (e.kind == ExpressionKind::unary &&
        (e.op == "++" || e.op == "--" || e.op == "delete")) {
      if (e.children.empty()) return;
      if (e.op != "delete")
        collect_access(e.children.at(0), s, AccessKind::read, false, ast_refs,
                       fn_ids, fn_names);
      collect_access(e.children.at(0), s, AccessKind::write, e.op == "delete",
                     ast_refs, fn_ids, fn_names);
      return;
    }
    if (e.kind == ExpressionKind::identifier ||
        e.kind == ExpressionKind::index || e.kind == ExpressionKind::member) {
      collect_access(e, s, AccessKind::read, true, ast_refs, fn_ids, fn_names);
      return;
    }
    if (e.kind == ExpressionKind::call) {
      collect_call(e, s, ast_refs, fn_ids, fn_names);
      return;
    }
    for (const auto& child : e.children)
      collect_facts(child, s, ast_refs, fn_ids, fn_names);
  }

  // Record referencedDeclaration AST IDs mapped to Expression IR IDs via a
  // parallel expression walker.
  Expression build_expr_with_refs(const json& node,
                                  std::unordered_map<IrId, long long>& ast_refs) {
    // Wrap expression() and also record Identifier/MemberAccess refs from AST
    Expression e = expression(node);
    collect_ast_refs(node, e, ast_refs);
    return e;
  }

  void collect_ast_refs(const json& node, const Expression& e,
                        std::unordered_map<IrId, long long>& ast_refs) {
    if (!node.is_object()) return;
    const auto type = str_or(node, "nodeType");
    if (type == "Identifier" && !modifier_arg_subs_.empty()) {
      const auto ref = int_or(node, "referencedDeclaration", 0);
      if (ref != 0 && modifier_arg_subs_.contains(ref)) {
        collect_ast_refs(*modifier_arg_subs_.at(ref), e, ast_refs);
        return;
      }
    }
    const auto ref = int_or(node, "referencedDeclaration", 0);
    if (ref != 0) ast_refs[e.id] = ref;
    if (type == "MemberAccess" && !e.children.empty()) {
      if (const auto* ex = obj_or(node, "expression"))
        collect_ast_refs(*ex, e.children[0], ast_refs);
    } else if (type == "IndexAccess" && e.children.size() >= 2) {
      if (const auto* b = obj_or(node, "baseExpression"))
        collect_ast_refs(*b, e.children[0], ast_refs);
      if (const auto* idx = obj_or(node, "indexExpression"))
        collect_ast_refs(*idx, e.children[1], ast_refs);
    } else if ((type == "BinaryOperation" || type == "Assignment") &&
               e.children.size() >= 2) {
      const bool a = type == "Assignment";
      if (const auto* l = obj_or(node, a ? "leftHandSide" : "leftExpression"))
        collect_ast_refs(*l, e.children[0], ast_refs);
      if (const auto* r = obj_or(node, a ? "rightHandSide" : "rightExpression"))
        collect_ast_refs(*r, e.children[1], ast_refs);
    } else if (type == "UnaryOperation" && !e.children.empty()) {
      if (const auto* sub = obj_or(node, "subExpression"))
        collect_ast_refs(*sub, e.children[0], ast_refs);
    } else if ((type == "FunctionCall" || type == "FunctionCallOptions") &&
               !e.children.empty()) {
      const bool opts = type == "FunctionCallOptions";
      if (const auto* ex = obj_or(node, "expression"))
        collect_ast_refs(*ex, e.children[0], ast_refs);
      if (const auto* args = arr_or(node, opts ? "options" : "arguments")) {
        for (std::size_t i = 0; i < args->size() && i + 1 < e.children.size();
             ++i)
          collect_ast_refs((*args)[i], e.children[i + 1], ast_refs);
      }
    } else if (type == "TupleExpression") {
      if (const auto* comps = arr_or(node, "components"))
        for (std::size_t i = 0; i < comps->size() && i < e.children.size(); ++i)
          collect_ast_refs((*comps)[i], e.children[i], ast_refs);
    }
  }

  Statement statement(
      const json& node, IrId parent,
      const std::unordered_map<long long, IrId>& fn_ids,
      const std::unordered_map<std::string, IrId>& fn_names_map,
      const json* placeholder_body = nullptr,
      const std::vector<PendingModifier>* mod_chain = nullptr,
      int mod_idx = -1,
      const std::string& body_file = "") {
    if (!node.is_object()) {
      Statement s;
      s.id = next_id_++;
      s.parent = parent;
      s.function = function_id_;
      return s;
    }
    const auto type = str_or(node, "nodeType");
    if (type == "PlaceholderStatement" && placeholder_body != nullptr) {
      // Splice inner modifier step or the function body cleanly here.
      auto saved_subs = modifier_arg_subs_;
      auto saved_file = current_location_file_;
      modifier_arg_subs_.clear();
      if (mod_chain && mod_idx + 1 < static_cast<int>(mod_chain->size())) {
        const auto& next_mod = (*mod_chain)[mod_idx + 1];
        for (const auto& [pid, arg_ptr] : next_mod.param_subs)
          modifier_arg_subs_[pid] = arg_ptr;
        current_location_file_ = next_mod.source_file;
        const json* mb = obj_or(*next_mod.def_node, "body");
        if (next_mod.app) next_mod.app->resolution = Resolution::resolved;
        Statement out = mb ? statement(*mb, parent, fn_ids, fn_names_map,
                                       placeholder_body, mod_chain, mod_idx + 1,
                                       body_file)
                           : statement(*placeholder_body, parent, fn_ids,
                                       fn_names_map);
        modifier_arg_subs_ = std::move(saved_subs);
        current_location_file_ = std::move(saved_file);
        return out;
      }
      current_location_file_ = body_file;
      Statement out =
          statement(*placeholder_body, parent, fn_ids, fn_names_map);
      modifier_arg_subs_ = std::move(saved_subs);
      current_location_file_ = std::move(saved_file);
      return out;
    }

    Statement s;
    s.id = next_id_++;
    s.parent = parent;
    s.function = function_id_;
    s.location = location(node);

    std::unordered_map<IrId, long long> ast_refs;
    auto add_expression = [&](const char* field) {
      if (node.contains(field) && node.at(field).is_object()) {
        s.expressions.push_back(
            build_expr_with_refs(node.at(field), ast_refs));
        collect_facts(s.expressions.back(), s, ast_refs, fn_ids, fn_names_map);
      }
    };

    if (type == "Block" || type == "UncheckedBlock") {
      s.kind = StatementKind::block;
      s.unchecked = type == "UncheckedBlock";
      scopes_.emplace_back();
      if (const auto* stmts = arr_or(node, "statements"))
        for (const auto& item : *stmts)
          s.statements.push_back(statement(item, s.id, fn_ids, fn_names_map,
                                           placeholder_body, mod_chain, mod_idx,
                                           body_file));
      scopes_.pop_back();
    } else if (type == "IfStatement") {
      s.kind = StatementKind::branch;
      add_expression("condition");
      if (s.expressions.empty()) {
        s.kind = StatementKind::unsupported;
        note(s.id, s.location, "IfStatement missing condition");
      } else {
        s.predicate = s.expressions.front().id;
      }
      if (const auto* tb = obj_or(node, "trueBody")) {
        scopes_.emplace_back();
        s.then_body.push_back(statement(*tb, s.id, fn_ids, fn_names_map,
                                        placeholder_body, mod_chain, mod_idx,
                                        body_file));
        scopes_.pop_back();
      } else {
        s.kind = StatementKind::unsupported;
        note(s.id, s.location, "IfStatement missing trueBody");
      }
      if (const auto* fb = obj_or(node, "falseBody")) {
        scopes_.emplace_back();
        s.else_body.push_back(statement(*fb, s.id, fn_ids, fn_names_map,
                                        placeholder_body, mod_chain, mod_idx,
                                        body_file));
        scopes_.pop_back();
      }
    } else if (type == "ExpressionStatement") {
      s.kind = StatementKind::expression;
      add_expression("expression");
      if (!s.expressions.empty()) {
        const auto& e = s.expressions.front();
        if (e.kind == ExpressionKind::call && !s.calls.empty() &&
            s.calls.front().kind == CallKind::builtin) {
          const auto& name = s.calls.front().name;
          if ((name == "require" || name == "assert") &&
              e.children.size() > 1) {
            s.kind = name == "require" ? StatementKind::require_guard
                                       : StatementKind::assert_guard;
            s.predicate = e.children[1].id;
          } else if (name == "revert") {
            s.kind = StatementKind::revert_statement;
          }
        }
      }
    } else if (type == "VariableDeclarationStatement") {
      s.kind = StatementKind::declaration;
      add_expression("initialValue");
      if (const auto* decls = arr_or(node, "declarations")) {
        for (const auto& decl : *decls)
          if (decl.is_object())
            s.declarations.push_back(variable(decl, VariableKind::local));
          else
            s.declarations.push_back(
                variable(json::object(), VariableKind::local));
      }
    } else if (type == "Return") {
      s.kind = StatementKind::return_statement;
      add_expression("expression");
    } else if (type == "RevertStatement") {
      s.kind = StatementKind::revert_statement;
      add_expression("errorCall");
    } else if (type == "EmitStatement") {
      s.kind = StatementKind::emit;
      add_expression("eventCall");
    } else {
      note(s.id, s.location,
           "Unsupported statement: " +
               (type.empty() ? std::string("unknown") : type) +
               "; body/effects were not analyzed");
    }
    if (s.calls.size() + s.state_accesses.size() > 1) {
      s.evaluation_order_known = false;
      note(s.id, s.location,
           "Subexpression execution order is unresolved; do not order effects "
           "by vector position");
    }
    return s;
  }

  Contract contract(const json& node) {
    Contract c;
    c.id = next_id_++;
    c.name = str_or(node, "name");
    c.kind = str_or(node, "contractKind", "contract");
    c.ast_id = int_or(node, "id", 0);
    current_location_file_ = file_;
    c.location = location(node);
    scopes_.clear();
    scopes_.emplace_back();
    function_names_.clear();

    const auto* base_arr = arr_or(node, "baseContracts");
    c.inherited = base_arr && !base_arr->empty();

    std::vector<AstContractRef> lin_chain;  // Base-to-derived order.
    if (const auto* lin = arr_or(node, "linearizedBaseContracts")) {
      for (const auto& idv : *lin)
        if (idv.is_number_integer())
          c.linearized_bases.push_back(idv.get<long long>());
    }
    bool all_bases_resolved = true;
    if (c.inherited) {
      if (!program_.typed || c.linearized_bases.empty()) {
        all_bases_resolved = false;
      } else {
        for (auto it = c.linearized_bases.rbegin();
             it != c.linearized_bases.rend(); ++it) {
          if (!ast_contracts_.contains(*it)) {
            all_bases_resolved = false;
            break;
          }
          lin_chain.push_back(ast_contracts_.at(*it));
        }
      }
      if (!all_bases_resolved)
        note(c.id, c.location,
             "Inherited declarations and behavior are unresolved");
    } else {
      lin_chain.push_back({&node, file_, c.name, c.kind, c.ast_id});
    }
    c.inheritance_resolved = !c.inherited || all_bases_resolved;

    // 1. Register state variables, modifier defs, and function signatures in
    // base-to-derived order (unless inheritance is unresolved).
    struct ModDefEntry {
      const json* node;
      std::string file;
      long long ast_id;
    };
    struct FuncDeclItem {
      const json* node;
      std::string file;
      std::string declaring_contract;
      bool inherited_entry{false};
    };
    std::vector<ModDefEntry> available_modifiers;
    std::unordered_map<long long, ModDefEntry> modifier_by_id;
    std::vector<FuncDeclItem> own_and_imported_funcs;
    std::unordered_map<long long, IrId> ast_fn_to_ir_id;
    std::unordered_map<std::string, IrId> fn_name_to_ir_id;
    std::vector<std::pair<FuncDeclItem, IrId>> registered_funcs;

    // First pass: collect function names defined on self (derived contract) so
    // non-virtual/overridden imported entry points are not shadowed or
    // duplicated.
    std::set<std::string> self_func_names;
    if (const auto* self_nodes = arr_or(node, "nodes")) {
      for (const auto& sn : *self_nodes)
        if (str_or(sn, "nodeType") == "FunctionDefinition") {
          const auto sname = str_or(sn, "name");
          if (!sname.empty()) self_func_names.insert(sname);
        }
    }

    auto register_contract_members = [&](const AstContractRef& ref,
                                         bool is_self) {
      current_location_file_ = ref.file;
      const auto* nodes = arr_or(*ref.node, "nodes");
      if (!nodes) return;
      for (const auto& item : *nodes) {
        const auto type = str_or(item, "nodeType");
        if (type == "VariableDeclaration") {
          c.variables.push_back(
              variable(item, VariableKind::state, ref.name));
          if (item.contains("value") && !item.at("value").is_null())
            note(c.variables.back().id, location(item),
                 "State initializer effects are not analyzed");
        } else if (type == "ModifierDefinition") {
          const auto mid = int_or(item, "id", 0);
          ModDefEntry mde{&item, ref.file, mid};
          available_modifiers.push_back(mde);
          if (mid != 0) modifier_by_id[mid] = mde;
        } else if (type == "FunctionDefinition") {
          const auto fn_name = str_or(item, "name");
          if (!fn_name.empty()) function_names_[fn_name] = true;
          const IrId fid = next_id_++;
          const auto fn_ast_id = int_or(item, "id", 0);
          if (fn_ast_id != 0) ast_fn_to_ir_id[fn_ast_id] = fid;
          if (!fn_name.empty()) fn_name_to_ir_id[fn_name] = fid;
          const bool is_ctor =
              bool_or(item, "isConstructor", false) ||
              str_or(item, "kind") == "constructor" ||
              (!fn_name.empty() && fn_name == ref.name);
          const auto vis = str_or(item, "visibility");
          const bool inherited_internal =
              !is_self && !is_ctor && (vis == "internal" || vis == "private");
          const bool inherited_imported_entry =
              !is_self && !is_ctor && ref.file != file_ &&
              (vis == "public" || vis == "external") &&
              !self_func_names.contains(fn_name);
          if (is_self || inherited_internal || inherited_imported_entry) {
            registered_funcs.push_back(
                {{&item, ref.file, ref.name, !is_self}, fid});
          }
        } else if (is_self) {
          note(c.id, location(item),
               "Contract member " + type + " is not expanded");
        }
      }
    };

    if (c.inheritance_resolved) {
      for (const auto& cref : lin_chain) {
        const bool is_self = (cref.node == &node);
        register_contract_members(cref, is_self);
      }
      // Also index library functions from any ContractDefinition with kind=="library"
      for (const auto& [aid, cref] : ast_contracts_) {
        if (cref.kind != "library") continue;
        const auto* nodes = arr_or(*cref.node, "nodes");
        if (!nodes) continue;
        for (const auto& item : *nodes) {
          if (str_or(item, "nodeType") != "FunctionDefinition") continue;
          const auto fn_ast_id = int_or(item, "id", 0);
          const auto* b = obj_or(item, "body");
          if (!b || fn_ast_id == 0) continue;
          const IrId fid = next_id_++;
          ast_fn_to_ir_id[fn_ast_id] = fid;
          registered_funcs.push_back(
              {{&item, cref.file, cref.name, true}, fid});
        }
      }
    } else {
      register_contract_members({&node, file_, c.name, c.kind, c.ast_id}, true);
    }

    // Also preserve Function->FunctionDefinition IR IDs consistently even if an
    // external library is added as a non-entry helper contract. Wait: libraries are
    // internal helpers only; mark their visibility "internal" if copied!
    for (const auto& [decl_item, fid] : registered_funcs) {
      const auto& item = *decl_item.node;
      current_location_file_ = decl_item.file;
      Function f;
      f.id = fid;
      function_id_ = f.id;
      f.contract = c.id;
      f.ast_id = int_or(item, "id", 0);
      f.declaring_contract = decl_item.declaring_contract;
      f.name = str_or(item, "name");
      const auto kind_str = str_or(item, "kind");
      f.is_constructor =
          bool_or(item, "isConstructor", false) ||
          kind_str == "constructor" ||
          (!f.name.empty() && f.name == decl_item.declaring_contract);
      if (f.name.empty()) f.name = kind_str.empty() ? "function" : kind_str;
      if (f.is_constructor) f.name = "constructor";
      f.visibility = str_or(item, "visibility");
      // Solidity 0.4.x omits or sets default visibility "public" on functions;
      // libraries added purely for internal call resolution must stay internal.
      if (decl_item.declaring_contract != c.name &&
          ast_contracts_by_name_.contains(decl_item.declaring_contract) &&
          ast_contracts_by_name_.at(decl_item.declaring_contract).kind ==
              "library") {
        f.visibility = "internal";
      }
      f.mutability = str_or(item, "stateMutability");
      f.location = location(item);
      scopes_.emplace_back();

      if (const auto* params = obj_or(item, "parameters"))
        if (const auto* plist = arr_or(*params, "parameters"))
          for (const auto& p : *plist)
            f.parameters.push_back(variable(p, VariableKind::parameter));
      if (const auto* rets = obj_or(item, "returnParameters"))
        if (const auto* rlist = arr_or(*rets, "parameters"))
          for (const auto& p : *rlist)
            f.returns.push_back(variable(p, VariableKind::return_value));

      const auto* mod_arr = arr_or(item, "modifiers");
      if (mod_arr && !mod_arr->empty()) {
        for (const auto& modifier : *mod_arr) {
          ModifierApplication application;
          application.id = next_id_++;
          const auto* mn = obj_or(modifier, "modifierName");
          application.name = mn ? str_or(*mn, "name") : "";
          application.location = location(modifier);
          if (const auto* args = arr_or(modifier, "arguments"))
            for (const auto& argument : *args)
              application.arguments.push_back(expression(argument));
          f.modifiers.push_back(std::move(application));
        }
      }

      if (const auto* body_ptr = obj_or(item, "body")) {
        std::vector<PendingModifier> expandable;
        bool all_mods_expandable =
            program_.typed && c.inheritance_resolved && !f.modifiers.empty();
        if (all_mods_expandable && mod_arr) {
          for (std::size_t mi = 0; mi < f.modifiers.size(); ++mi) {
            const auto& mod_json = (*mod_arr)[mi];
            const auto* mn = obj_or(mod_json, "modifierName");
            const long long mod_ref = mn ? int_or(*mn, "referencedDeclaration", 0) : 0;
            const ModDefEntry* chosen = nullptr;
            if (mod_ref != 0 && modifier_by_id.contains(mod_ref)) {
              chosen = &modifier_by_id.at(mod_ref);
            } else {
              for (auto it = available_modifiers.rbegin();
                   it != available_modifiers.rend(); ++it) {
                if (str_or(*it->node, "name") == f.modifiers[mi].name) {
                  chosen = &*it;
                  break;
                }
              }
            }
            if (!chosen) {
              all_mods_expandable = false;
              break;
            }
            const auto* m_body = obj_or(*chosen->node, "body");
            if (!m_body || count_placeholders(*m_body) != 1) {
              all_mods_expandable = false;
              break;
            }
            const auto* m_params = obj_or(*chosen->node, "parameters");
            const auto* mp_arr = m_params ? arr_or(*m_params, "parameters") : nullptr;
            const auto* ma_arr = arr_or(mod_json, "arguments");
            const std::size_t mp_count = mp_arr ? mp_arr->size() : 0;
            const std::size_t ma_count = ma_arr ? ma_arr->size() : 0;
            if (mp_count != ma_count) {
              all_mods_expandable = false;
              break;
            }
            std::vector<std::pair<long long, const json*>> subs;
            bool args_ok = true;
            for (std::size_t k = 0; k < mp_count; ++k) {
              const auto pid = int_or((*mp_arr)[k], "id", 0);
              if (pid == 0 || !is_simple_modifier_arg((*ma_arr)[k])) {
                args_ok = false;
                break;
              }
              subs.push_back({pid, &(*ma_arr)[k]});
            }
            if (!args_ok) {
              all_mods_expandable = false;
              break;
            }
            expandable.push_back({&f.modifiers[mi], chosen->node, chosen->file,
                                  std::move(subs), static_cast<int>(mi)});
          }
        }

        if (!f.modifiers.empty() && !all_mods_expandable) {
          note(f.id, f.location,
               "Modifier applications are not expanded; function reachability "
               "is unresolved");
          f.body =
              statement(*body_ptr, no_id, ast_fn_to_ir_id, fn_name_to_ir_id);
        } else if (all_mods_expandable && !expandable.empty()) {
          const auto& first_mod = expandable[0];
          modifier_arg_subs_.clear();
          for (const auto& [pid, arg_ptr] : first_mod.param_subs)
            modifier_arg_subs_[pid] = arg_ptr;
          current_location_file_ = first_mod.source_file;
          first_mod.app->resolution = Resolution::resolved;
          const auto* first_body = obj_or(*first_mod.def_node, "body");
          f.body = statement(*first_body, no_id, ast_fn_to_ir_id,
                             fn_name_to_ir_id, body_ptr, &expandable, 0,
                             decl_item.file);
          modifier_arg_subs_.clear();
        } else {
          f.body =
              statement(*body_ptr, no_id, ast_fn_to_ir_id, fn_name_to_ir_id);
        }
      }
      scopes_.pop_back();
      current_location_file_ = file_;
      c.functions.push_back(std::move(f));
    }
    current_location_file_ = file_;
    return c;
  }
};
}  // namespace

Program build_ir(const nlohmann::json& output, const std::string& source,
                 const std::string& file) {
  return Builder(source, file).build(output);
}
}  // namespace smartshield
