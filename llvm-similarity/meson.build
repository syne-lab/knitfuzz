project(
    'llvm-jaccard',
    'cpp',
    subproject_dir: 'vendor'
)

llvm_dep = dependency('llvm', version: '>= 13.0.0')

if not llvm_dep.found()
    error('LLVM not found')
endif

subdir('src')
subdir('test')
