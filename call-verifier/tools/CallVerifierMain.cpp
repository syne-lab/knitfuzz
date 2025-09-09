//========================================================================
// FILE:
//    CallVerifierMain.cpp
//
// DESCRIPTION:
//    A command-line tool that checks if a given function is
//    being called in the input LLVM file. Internally it uses the
//    SockCallVerifier pass.
//
// USAGE:
//    # First, generate an LLVM file:
//      clang -emit-llvm <input-file> -c -o <output-llvm-file> 
//    # Now you can run this tool as follows:
//      <BUILD/DIR>/bin/callverifier <output-llvm-file> <function-name>
//
// Author: Knitfuzz Authors
// License: MIT
//========================================================================
#include "SockCallVerifier.h"

#include "llvm/IRReader/IRReader.h"
#include "llvm/Passes/PassBuilder.h"
#include "llvm/Support/CommandLine.h"
#include "llvm/Support/SourceMgr.h"
#include "llvm/Support/raw_ostream.h"

using namespace llvm;

//===----------------------------------------------------------------------===//
// Command line options
//===----------------------------------------------------------------------===//
static cl::OptionCategory CallVerifierCategory{"call verifier options"};

static cl::opt<std::string> InputModule{cl::Positional,
                                        cl::desc{"<Module to analyze>"},
                                        cl::value_desc{"bitcode filename"},
                                        cl::init(""),
                                        cl::Required,
                                        cl::cat{CallVerifierCategory}};

static cl::opt<std::string> FunctionName{cl::Positional,
                                        cl::desc{"<Function to look for>"},
                                        cl::value_desc{"function name (a string)"},
                                        cl::init(""),
                                        cl::Required,
                                        cl::cat{CallVerifierCategory}};

//===----------------------------------------------------------------------===//
// callverifier - implementation
//===----------------------------------------------------------------------===//
static void checkCall(Module &M) {
  // Create a module pass manager and add StaticCallCounterPrinter to it.
  ModulePassManager MPM;
  MPM.addPass(SockCallVerifier(llvm::errs(), FunctionName.getValue()));

  // Create an analysis manager and register StaticCallCounter with it.
  ModuleAnalysisManager MAM;
  // MAM.registerPass([&] { return; });

  // Register all available module analysis passes defined in PassRegisty.def.
  // We only really need PassInstrumentationAnalysis (which is pulled by
  // default by PassBuilder), but to keep this concise, let PassBuilder do all
  // the _heavy-lifting_.
  PassBuilder PB;
  PB.registerModuleAnalyses(MAM);

  // Finally, run the passes registered with MPM
  MPM.run(M, MAM);
}

//===----------------------------------------------------------------------===//
// Main driver code.
//===----------------------------------------------------------------------===//
int main(int Argc, char **Argv) {
  // Hide all options apart from the ones specific to this tool
  cl::HideUnrelatedOptions(CallVerifierCategory);

  cl::ParseCommandLineOptions(Argc, Argv,
                              "Checks if a desired function is "
                              "being called in the input IR file\n");

  // Makes sure llvm_shutdown() is called (which cleans up LLVM objects)
  //  http://llvm.org/docs/ProgrammersManual.html#ending-execution-with-llvm-shutdown
  llvm_shutdown_obj SDO;

  // Parse the IR file passed on the command line.
  SMDiagnostic Err;
  LLVMContext Ctx;
  std::unique_ptr<Module> M = parseIRFile(InputModule.getValue(), Err, Ctx);

  if (!M) {
    errs() << "Error reading bitcode file: " << InputModule << "\n";
    Err.print(Argv[0], errs());
    return -1;
  }

  // Run the analysis and print the results
  checkCall(*M);

  return 0;
}
