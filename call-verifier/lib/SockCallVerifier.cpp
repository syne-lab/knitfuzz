//=============================================================================
// FILE: 
//    SockCallVerifier.cpp 
//
// DESCRIPTION:
//    Visits each call instruction in each BB in every function and checks if
//    the given function name exists. 
//    Prints the output to stderr.
//
//
// USAGE:
//    1. New PM
//      opt -load-pass-plugin libSockCallVerifier.so `\`
//        -passes="sockcall" `\`
//        -disable-output <input-llvm-file>
//
// Author: Knitfuzz Authors
// License: MIT
//=============================================================================

#include "SockCallVerifier.h"
#include "llvm/Passes/PassBuilder.h"
#include "llvm/Passes/PassPlugin.h"


using namespace llvm;


//#define SOCKDEBUG 
#ifdef SOCKDEBUG
#define MYLLVM_DEBUG(X) do{X;}while(false)
#else
#define MYLLVM_DEBUG(X) do{}while(false)
#endif

static void printResult(raw_ostream &OutS,
                                const ResultCallMap &Res, bool isPresent);


// This method implements what the pass does
void SockCallVerifier::visitor(llvm::Module &M) {
  // llvm::MapVector<const llvm::Function *, unsigned> Res;
  ResultCallMap Res;
  
  bool isPresent = false;
  
  MYLLVM_DEBUG(llvm::dbgs() << "desired_name: " << func_name.c_str() << "\n");

  for (auto &Func : M) {

    MYLLVM_DEBUG(llvm::dbgs() << "current_func_name: " << Func.getName().str().c_str() << "\n");

    for (auto &BB : Func) {
      for (auto &Ins : BB) {

        // If this is a call instruction then CB will be not null.
        auto *CB = dyn_cast<CallBase>(&Ins);
        if (nullptr == CB) {
          continue;
        }

        // If CB is a direct function call then DirectInvoc will be not null.
        auto DirectInvoc = CB->getCalledFunction();
        if (nullptr == DirectInvoc) {
          continue;
        }

        if (DirectInvoc->getName().equals(func_name)){
          // found the desired function
          isPresent = true;
        }

        MYLLVM_DEBUG(llvm::dbgs() << "called_func_name: " << DirectInvoc->getName().str().c_str() << "\n");

        // We have a direct function call - update the count for the function
        // being called.
        auto CallCount = Res.find(DirectInvoc);
        if (Res.end() == CallCount) {
          CallCount = Res.insert(std::make_pair(DirectInvoc, 0)).first;
        }
        ++CallCount->second;
      }
    }
  }

#ifdef SOCKDEBUG
  printResult(llvm::errs(), Res, isPresent);  
#endif
  OS << func_name << " is present: " << (isPresent? "yes": "no") << "\n\n";
}

// New PM implementation


PreservedAnalyses SockCallVerifier::run(llvm::Module &M, llvm::ModuleAnalysisManager &MAM) {
  visitor(M);
  return PreservedAnalyses::all();
}





//------ Helper function -------//
static void printResult(raw_ostream &OutS,
                                const ResultCallMap &Res, bool isPresent) {
  OutS << "================================================="
       << "\n";
  OutS << "LLVM-TUTOR: static analysis results\n";
  OutS << "=================================================\n";
  const char *str1 = "NAME";
  const char *str2 = "#N DIRECT CALLS";
  OutS << format("%-20s %-10s\n", str1, str2);
  OutS << "-------------------------------------------------"
       << "\n";

  for (auto &CallCount : Res) {
    OutS << format("%-20s %-10lu\n", CallCount.first->getName().str().c_str(),
                   CallCount.second);
  }

  OutS << "-------------------------------------------------"
       << "\n\n";
  OutS << "Present: " << (isPresent? "yes": "no") << "\n\n";

  return;
}

//-----------------------------------------------------------------------------
// New PM Registration
//-----------------------------------------------------------------------------

llvm::PassPluginLibraryInfo getSockCallVerifierPluginInfo() {
  return {LLVM_PLUGIN_API_VERSION, "SockCallVerifier", LLVM_VERSION_STRING,
          [](PassBuilder &PB) {
            PB.registerPipelineParsingCallback(
                [](StringRef Name, ModulePassManager &MPM,
                   ArrayRef<PassBuilder::PipelineElement>) {
                  if (Name == "sockcall") {
                    MPM.addPass(SockCallVerifier(llvm::errs(), "bar"));
                    return true;
                  }
                  return false;
                });
          }};
}

// This is the core interface for pass plugins. It guarantees that 'opt' will
// be able to recognize HelloWorld when added to the pass pipeline on the
// command line, i.e. via '-passes=hello-world'
extern "C" LLVM_ATTRIBUTE_WEAK ::llvm::PassPluginLibraryInfo
llvmGetPassPluginInfo() {
  return getSockCallVerifierPluginInfo();
}


