llvm_dep = dependency('llvm', version: '>= 13.0.0')
openmp_dep = dependency('openmp')

executable('llvm-jaccard',
    'main.cpp',
    dependencies: [llvm_dep],
    include_directories: ['../include'],
)

executable('llvm-similarity',
    'similarity.cpp',
    dependencies: [openmp_dep],
    include_directories: ['../include'],
)
