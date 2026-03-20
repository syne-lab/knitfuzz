# llvm-jaccard

This project is used to evaluate the similarity between two LLVM IR files using the Jaccard index algorithm and llvm's built-in similarity finder.

Used in knitfuzz project to evaluate the diversity of the generated programs.

## Requirements

- Meson
- LLVM >= 13
- Ninja

## Build

```bash
make build
```

## Binary is available at

`build/src/llvm-jaccard`
`build/src/llvm-similarity`

They are dynamically linked to LLVM libraries.

`llvm-similarity` runs `llvm-jaccard` in parallel and outputs the similarity score of a series of c files. 
