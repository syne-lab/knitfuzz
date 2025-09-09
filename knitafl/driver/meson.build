project(
    'fuzzdriver',
    'c',
    'cpp'
)

executable('fuzzdriver',
    'src/cw.c',
    'src/forksrv.c',
    'src/fuzzdriver.c',
    'src/kcov.c',
    'src/namespace.c',
    'src/siphash.c',
    'src/utils.c',
    include_directories: ['./include'],
    install: true,
    install_dir: '/root/workspace/bin',
)


catch2_with_main = dependency('catch2-with-main', required: false)
if catch2_with_main.found()
    test_cw = executable('test_cw',
        'src/cw.c',
        'test/test_cw.cpp',
        include_directories: ['./include'],
        dependencies: catch2_with_main,
    )
    test('[test_cw]', test_cw)
endif
