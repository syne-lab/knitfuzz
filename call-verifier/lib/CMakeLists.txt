# MIT License
# 
# Copyright (c) 2019 Andrzej Warzyński
# 
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# 
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# 
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# Original location: https://github.com/banach-space/llvm-tutor/blob/56f70b380516738009fb682bc0146358397ae664/lib/CMakeLists.txt
# Adapted by Knitfuzz Authors


# THE LIST OF PLUGINS AND THE CORRESPONDING SOURCE FILES
# ======================================================
set(LLVM_TUTOR_PLUGINS
#    StaticCallCounter
#    DynamicCallCounter
#    FindFCmpEq
#    ConvertFCmpEq
#    InjectFuncCall
#    MBAAdd
#    MBASub
#    RIV
#    DuplicateBB
#    OpcodeCounter
#    MergeBB
#    BBCounter
#    MyDebug
    SockCallVerifier
    )

#set(StaticCallCounter_SOURCES
#  StaticCallCounter.cpp)
#set(DynamicCallCounter_SOURCES
#  DynamicCallCounter.cpp)
#set(FindFCmpEq_SOURCES
#  FindFCmpEq.cpp)
#set(ConvertFCmpEq_SOURCES
#  ConvertFCmpEq.cpp)
#set(InjectFuncCall_SOURCES
#  InjectFuncCall.cpp)
#set(MBAAdd_SOURCES
#  MBAAdd.cpp
#  Ratio.cpp)
#set(MBASub_SOURCES
#  MBASub.cpp
#  Ratio.cpp)
#set(RIV_SOURCES
#  RIV.cpp)
#set(DuplicateBB_SOURCES
#  DuplicateBB.cpp)
#set(OpcodeCounter_SOURCES
#  OpcodeCounter.cpp)
#set(MergeBB_SOURCES
#  MergeBB.cpp)
#set(BBCounter_SOURCES
#  BBCounter.cpp)
#set(MyDebug_SOURCES
#  MyDebug.cpp)
set(SockCallVerifier_SOURCES
  SockCallVerifier.cpp)


# CONFIGURE THE PLUGIN LIBRARIES
# ==============================
foreach( plugin ${LLVM_TUTOR_PLUGINS} )
    # Create a library corresponding to 'plugin'
    add_library(
      ${plugin}
      SHARED
      ${${plugin}_SOURCES}
      )

    # Configure include directories for 'plugin'
    target_include_directories(
      ${plugin}
      PRIVATE
      "${CMAKE_CURRENT_SOURCE_DIR}/../include"
    )

    # On Darwin (unlike on Linux), undefined symbols in shared objects are not
    # allowed at the end of the link-edit. The plugins defined here:
    #  - _are_ shared objects
    #  - reference symbols from LLVM shared libraries, i.e. symbols which are
    #    undefined until those shared objects are loaded in memory (and hence
    #    _undefined_ during static linking)
    # The build will fail with errors like this:
    #    "Undefined symbols for architecture x86_64"
    # with various LLVM symbols being undefined. Since those symbols are later
    # loaded and resolved at runtime, these errors are false positives.
    # This behaviour can be modified via the '-undefined' OS X linker flag as
    # follows.
    target_link_libraries(
      ${plugin}
      "$<$<PLATFORM_ID:Darwin>:-undefined dynamic_lookup>"
      )
endforeach()
