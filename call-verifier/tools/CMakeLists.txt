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

# Original location: https://github.com/banach-space/llvm-tutor/blob/56f70b380516738009fb682bc0146358397ae664/tools/CMakeLists.txt
# Adapted by Knitfuzz Authors

#add_executable(static
#  StaticMain.cpp
#  ../lib/StaticCallCounter.cpp
#)
#
#target_link_libraries(static
#  LLVMCore
#  LLVMPasses
#  LLVMIRReader
#  LLVMSupport
#  )
#
#target_include_directories(
#  static
#  PRIVATE
#  "${CMAKE_CURRENT_SOURCE_DIR}/../include")


 add_executable(callverifier
  CallVerifierMain.cpp
  ../lib/SockCallVerifier.cpp
)

target_link_libraries(callverifier
  LLVMCore
  LLVMPasses
  LLVMIRReader
  LLVMSupport
  )

target_include_directories(
  callverifier
  PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../include")

