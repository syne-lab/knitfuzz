//========================================================================
// FILE:
//    SockCallVerifier.h
//
// DESCRIPTION:
//    Declares the SockCallVerifier Passes
//      * new pass manager interface
//
// Author: Knitfuzz Authors
// License: MIT
//========================================================================
#ifndef LLVM_SOCKCALLVERIFIER_H
#define LLVM_SOCKCALLVERIFIER_H

#include "llvm/ADT/MapVector.h"
#include "llvm/IR/AbstractCallSite.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/PassManager.h"
#include "llvm/Pass.h"
#include "llvm/Support/raw_ostream.h"


using ResultCallMap = llvm::MapVector<const llvm::Function *, unsigned>;

class SockCallVerifier
    : public llvm::PassInfoMixin<SockCallVerifier> {
public:
  explicit SockCallVerifier(llvm::raw_ostream &OutS, std::string functionName) : OS(OutS) {
    func_name = functionName;    
  }

  llvm::PreservedAnalyses run(llvm::Module &M, llvm::ModuleAnalysisManager &MAM);

  void visitor(llvm::Module &M);
  // Part of the official API:
  //  https://llvm.org/docs/WritingAnLLVMNewPMPass.html#required-passes
  static bool isRequired() { return true; }

private:
  llvm::raw_ostream &OS;
  std::string func_name;  
};



#endif // LLVM_SOCKCALLVERIFIER_H
