#include <cassert>
#include <cstddef>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include "omp.h"

struct PCloseDeleter {
    void operator()(FILE* file) const {
        if (file) {
            pclose(file);
        }
    }
};

std::string execute_command(const std::string& cmd) {
    const char* command = cmd.c_str();
    std::string result;

    // Open a pipe to read the command's output
    std::unique_ptr<FILE, PCloseDeleter> pipe(popen(command, "r"));
    if (!pipe) {
        throw std::runtime_error("popen() failed!");
    }

    // Read the output into a string
    char buffer[128];
    while (fgets(buffer, sizeof(buffer), pipe.get()) != nullptr) {
        result += buffer;
    }

    return result;
}

std::vector<std::string> glob(const std::string& pattern) {
    std::string cmd = "ls " + pattern;
    std::string result = execute_command(cmd);
    std::vector<std::string> files;
    std::string file;
    for (char c: result) {
        if (c == '\n') {
            files.push_back(file);
            file.clear();
        } else {
            file += c;
        }
    }
    return files;
}

std::filesystem::path create_temp_folder() {
    // Create a temporary directory
    std::filesystem::path temp_folder = std::filesystem::temp_directory_path() / "llvm-jaccard";
    std::filesystem::create_directory(temp_folder);
    return temp_folder;
}

int main(int argc, char* argv[]) {
    std::string pattern = argv[1] + std::string("/good/*.c");
    std::vector<std::string> source_files = glob(pattern);
    std::vector<std::string> files;
    auto temp_folder = create_temp_folder();
#pragma omp parallel for
    for (size_t i = 1; i <= source_files.size(); i++) {
        std::string file = source_files[i - 1];
        execute_command("clang -Ihelper -S -O2 -emit-llvm " + file + " -o " + temp_folder.string() +
                        "/" + std::to_string(i) + ".ll");
    }
    for (size_t i = 1; i <= source_files.size(); i++) {
        files.push_back(temp_folder.string() + "/" + std::to_string(i) + ".ll");
    }
    size_t file_size = files.size();
    size_t result_size = file_size * (file_size - 1) / 2;
    double* results = new double[result_size];
    for (size_t i = 0; i < file_size; i++) {
#pragma omp parallel for
        for (size_t j = i + 1; j < file_size; j++) {
            std::string cmd = "llvm-jaccard " + files[i] + " " + files[j];
            double result = std::stod(execute_command(cmd));
            results[i * (2 * file_size - i - 1) / 2 + (j - i - 1)] = result;
        }
    }

    char filename[100];
    snprintf(filename, sizeof(filename), "%s-result.csv", argv[1]);

    FILE *fp = fopen(filename, "w");
    if (fp == nullptr) {
        perror("Failed to open file");
        return 1;
    }

    for (size_t i = 0; i < result_size; i++) {
        fprintf(fp, "%f\n", results[i]);
    }
    return 0;
}