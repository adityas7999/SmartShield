#include "smartshield/analyzer.hpp"

#include <iostream>
#include <nlohmann/json.hpp>
#include <stdexcept>
#include <string>

namespace {
using json = nlohmann::json;

void expect(bool condition, const std::string& message) {
  if (!condition) throw std::runtime_error(message);
}

json make_typed_ast_with_nulls() {
  const std::string src_name = "Nulls.sol";
  json fn = {
      {"nodeType", "FunctionDefinition"},
      {"id", 10},
      {"name", "broken"},
      {"visibility", "public"},
      {"stateMutability", "nonpayable"},
      {"kind", nullptr},
      {"documentation", nullptr},
      {"superFunction", nullptr},
      {"parameters", {{"nodeType", "ParameterList"}, {"parameters", json::array()}}},
      {"returnParameters", {{"nodeType", "ParameterList"}, {"parameters", json::array()}}},
      {"modifiers", json::array({{{"nodeType", "ModifierInvocation"},
                                  {"modifierName", {{"nodeType", "Identifier"}, {"name", "unknownMod"}, {"referencedDeclaration", nullptr}}},
                                  {"arguments", nullptr}}})},
      {"body",
       {{"nodeType", "Block"},
        {"src", "10:40:0"},
        {"statements",
         json::array({{{"nodeType", "VariableDeclarationStatement"},
                       {"initialValue", nullptr},
                       {"declarations",
                        json::array({{{"nodeType", "VariableDeclaration"},
                                      {"id", 11},
                                      {"name", "x"},
                                      {"typeName", nullptr},
                                      {"value", nullptr},
                                      {"typeDescriptions", {{"typeIdentifier", nullptr}, {"typeString", nullptr}}}}})}},
                      {{"nodeType", "ExpressionStatement"},
                       {"expression",
                        {{"nodeType", "Literal"},
                         {"value", nullptr},
                         {"hexValue", "61"},
                         {"typeDescriptions", nullptr},
                         {"src", "20:2:0"}}}},
                      {{"nodeType", "IfStatement"},
                       {"condition",
                        {{"nodeType", "Identifier"},
                         {"name", "flag"},
                         {"referencedDeclaration", nullptr},
                         {"src", "25:4:0"}}},
                       {"trueBody", {{"nodeType", "Block"}, {"statements", json::array()}}},
                       {"falseBody", nullptr}}})}}},
  };
  json contract = {
      {"nodeType", "ContractDefinition"},
      {"id", 5},
      {"name", "Nulls"},
      {"contractKind", "contract"},
      {"documentation", nullptr},
      {"baseContracts", json::array()},
      {"linearizedBaseContracts", json::array({5})},
      {"nodes", json::array({fn})},
  };
  return {{"sources",
           {{src_name,
             {{"ast",
               {{"nodeType", "SourceUnit"},
                {"exportedSymbols", {{"Nulls", json::array({5})}}},
                {"nodes", json::array({contract})}}}}}}}};
}
}  // namespace

int main() {
  try {
    smartshield::Analyzer analyzer;
    const std::string dummy_source(200, 'a');

    // 1. Null-field defensive AST ingestion must not throw or crash
    const auto res_null = analyzer.analyze(make_typed_ast_with_nulls(), dummy_source, "Nulls.sol");
    expect(res_null["status"] == "partial", "unresolved modifier must remain partial");
    expect(res_null.contains("functionResults") && res_null["functionResults"].size() == 1,
           "functionResults must report the analyzed entry point");
    expect(res_null["functionResults"][0]["status"] == "unsupported",
           "broken function must report unsupported status");

    // 2. Malformed node missing required fields returns controlled partial/unsupported
    json malformed = {
        {"sources",
         {{"Bad.sol",
           {{"ast",
             {{"nodeType", "SourceUnit"},
              {"exportedSymbols", json::object()},
              {"nodes",
               json::array({{{"nodeType", "ContractDefinition"},
                              {"id", 1},
                              {"name", "Bad"},
                              {"nodes",
                               json::array({{{"nodeType", "FunctionDefinition"},
                                              {"id", 2},
                                              {"name", "f"},
                                              {"visibility", "public"},
                                              {"body",
                                               {{"nodeType", "Block"},
                                                {"statements",
                                                 json::array({{{"nodeType", "IfStatement"},
                                                               {"condition", nullptr},
                                                               {"trueBody", nullptr}}})}}}}})}}})}}}}}}}};
    const auto res_mal = analyzer.analyze(malformed, dummy_source, "Bad.sol");
    expect(res_mal["status"] == "partial", "malformed IfStatement must be fail-closed partial");
    expect(res_mal["functionResults"][0]["status"] == "unsupported",
           "malformed function must be marked unsupported");

    std::cout << "SmartShield C++ improvement & null-safety unit tests passed\n";
    return 0;
  } catch (const std::exception& err) {
    std::cerr << "Failure: " << err.what() << '\n';
    return 1;
  }
}
