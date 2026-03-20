#include <cstdio>
#include <vector>

#include "llvm/ADT/StringRef.h"
#include <llvm/ADT/ArrayRef.h>
#include "llvm/Analysis/IRSimilarityIdentifier.h"
#include <llvm/IR/Instruction.h>
#include "llvm/IR/Function.h"
#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/IR/Type.h"
#include "llvm/IRReader/IRReader.h"
#include "llvm/Support/CommandLine.h"
#include "llvm/Support/SourceMgr.h"
#include "llvm/Support/WithColor.h"

using namespace llvm;

/// Reads a module from a file.  On error, messages are written to stderr
/// and null is returned.
static std::unique_ptr<Module> readModule(LLVMContext& Context, StringRef Name) {
    SMDiagnostic Diag;
    std::unique_ptr<Module> M = parseIRFile(Name, Diag, Context);
    if (!M) Diag.print("llvm-jaccard", errs());
    return M;
}

cl::OptionCategory JaccardCategory("llvm-jaccard Options");

static cl::opt<std::string> LeftFilename(cl::Positional,
                                         cl::desc("<first file>"),
                                         cl::Required,
                                         cl::cat(JaccardCategory));
static cl::opt<std::string> RightFilename(cl::Positional,
                                          cl::desc("<second file>"),
                                          cl::Required,
                                          cl::cat(JaccardCategory));

int main(int argc, char** argv) {
    cl::HideUnrelatedOptions({&JaccardCategory, &getColorCategory()});
    cl::ParseCommandLineOptions(argc, argv);

    LLVMContext Context;

    // Load both modules.  Die if that fails.
    std::unique_ptr<Module> LModule = readModule(Context, LeftFilename);
    std::unique_ptr<Module> RModule = readModule(Context, RightFilename);
    if (!LModule || !RModule) return 1;

    DenseMap<Instruction*, unsigned> LInstMap;
    DenseMap<Instruction*, unsigned> RInstMap;
    for (Function& F: *LModule) {
        for (auto& BB: F) {
            for (auto& I: BB) {
                LInstMap[&I] = 0;
            }
        }
    }
    for (Function& F: *RModule) {
        for (auto& BB: F) {
            for (auto& I: BB) {
                RInstMap[&I] = 0;
            }
        }
    }

    IRSimilarity::IRSimilarityIdentifier SimIdent;
    std::unique_ptr<Module> Modules[] = {std::move(LModule), std::move(RModule)};
    IRSimilarity::SimilarityGroupList SimilaritySections =
        SimIdent.findSimilarity(ArrayRef<std::unique_ptr<Module>>(Modules, 2));

    for (const auto& SimilaritySection: SimilaritySections) {
        bool LFound = false;
        bool RFound = false;
        std::vector<Instruction*> LPendings;
        std::vector<Instruction*> RPendings;
        for (const auto& SimilarityGroup: SimilaritySection) {
            for (const auto& SimilarityCandidate: SimilarityGroup) {
                if (LInstMap.find(SimilarityCandidate.Inst) != LInstMap.end()) {
                    LPendings.push_back(SimilarityCandidate.Inst);
                    LFound = true;
                }
                if (RInstMap.find(SimilarityCandidate.Inst) != RInstMap.end()) {
                    RPendings.push_back(SimilarityCandidate.Inst);
                    RFound = true;
                }
            }
            if (LFound && RFound) {
                for (auto& I: LPendings) {
                    LInstMap[I] = 1;
                }
                for (auto& I: RPendings) {
                    RInstMap[I] = 1;
                }
            }
        }
    }

    unsigned LCount = 0;
    for (auto& kv: LInstMap) {
        if (kv.second == 1) {
            LCount++;
        }
    }
    unsigned RCount = 0;
    for (auto& kv: RInstMap) {
        if (kv.second == 1) {
            RCount++;
        }
    }
    unsigned LIntersectionR = LCount > RCount ? RCount : LCount;
    unsigned LUnionR = LInstMap.size() + RInstMap.size() - LIntersectionR;
    double Jaccard = (double)LIntersectionR / LUnionR;
    printf("%f\n", Jaccard);
    return 0;
}