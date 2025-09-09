#define _GNU_SOURCE
#include <sys/socket.h>
#include <sys/mman.h>
#include <sys/epoll.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <signal.h>
#include <sys/wait.h>
#include "fuzz.h"

void test_socket_creation(int domain, int type, int protocol) {
    printf("Testing socket creation: domain=%d, type=%d, protocol=%d\n", domain, type, protocol);
    int sock = socket(domain, type, protocol);
    if (sock >= 0) {
        printf("  Socket created successfully: fd=%d\n", sock);
        close(sock);
    } else {
        printf("  Socket creation failed: %s\n", strerror(errno));
    }
}

void enumerate_socket_types() {
    printf("=== Enumerating AF_SMC socket types ===\n");
    
    // Common socket types to test with AF_SMC
    int types[] = {SOCK_STREAM, SOCK_DGRAM, SOCK_RAW, SOCK_SEQPACKET, SOCK_RDM};
    int protocols[] = {0, 1, 6, 17}; // Default, ICMP, TCP, UDP
    
    for (int i = 0; i < sizeof(types)/sizeof(types[0]); i++) {
        for (int j = 0; j < sizeof(protocols)/sizeof(protocols[0]); j++) {
            test_socket_creation(AF_SMC, types[i], protocols[j]);
        }
    }
}

void test_socket_options(int sock) {
    printf("=== Testing socket options ===\n");
    
    // Test various socket options
    int opt_val;
    socklen_t opt_len = sizeof(opt_val);
    
    // SO_REUSEADDR
    opt_val = 1;
    if (setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &opt_val, sizeof(opt_val)) == 0) {
        printf("  SO_REUSEADDR set successfully\n");
    } else {
        printf("  SO_REUSEADDR failed: %s\n", strerror(errno));
    }
    
    // Get SO_REUSEADDR
    if (getsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &opt_val, &opt_len) == 0) {
        printf("  SO_REUSEADDR value: %d\n", opt_val);
    } else {
        printf("  getsockopt SO_REUSEADDR failed: %s\n", strerror(errno));
    }
    
    // SO_KEEPALIVE
    opt_val = 1;
    if (setsockopt(sock, SOL_SOCKET, SO_KEEPALIVE, &opt_val, sizeof(opt_val)) == 0) {
        printf("  SO_KEEPALIVE set successfully\n");
    } else {
        printf("  SO_KEEPALIVE failed: %s\n", strerror(errno));
    }
    
    // SO_RCVBUF
    opt_val = 65536;
    if (setsockopt(sock, SOL_SOCKET, SO_RCVBUF, &opt_val, sizeof(opt_val)) == 0) {
        printf("  SO_RCVBUF set successfully\n");
    } else {
        printf("  SO_RCVBUF failed: %s\n", strerror(errno));
    }
    
    // Get SO_RCVBUF
    opt_len = sizeof(opt_val);
    if (getsockopt(sock, SOL_SOCKET, SO_RCVBUF, &opt_val, &opt_len) == 0) {
        printf("  SO_RCVBUF value: %d\n", opt_val);
    } else {
        printf("  getsockopt SO_RCVBUF failed: %s\n", strerror(errno));
    }
    
    // SO_SNDBUF
    opt_val = 65536;
    if (setsockopt(sock, SOL_SOCKET, SO_SNDBUF, &opt_val, sizeof(opt_val)) == 0) {
        printf("  SO_SNDBUF set successfully\n");
    } else {
        printf("  SO_SNDBUF failed: %s\n", strerror(errno));
    }
    
    // Test TCP-specific options if applicable
    opt_val = 1;
    if (setsockopt(sock, IPPROTO_TCP, TCP_NODELAY, &opt_val, sizeof(opt_val)) == 0) {
        printf("  TCP_NODELAY set successfully\n");
    } else {
        printf("  TCP_NODELAY failed: %s\n", strerror(errno));
    }
    
    // Test SO_LINGER
    struct linger linger_opt;
    linger_opt.l_onoff = 1;
    linger_opt.l_linger = 10;
    if (setsockopt(sock, SOL_SOCKET, SO_LINGER, &linger_opt, sizeof(linger_opt)) == 0) {
        printf("  SO_LINGER set successfully\n");
    } else {
        printf("  SO_LINGER failed: %s\n", strerror(errno));
    }
    
    // Get SO_LINGER
    socklen_t linger_len = sizeof(linger_opt);
    if (getsockopt(sock, SOL_SOCKET, SO_LINGER, &linger_opt, &linger_len) == 0) {
        printf("  SO_LINGER value: onoff=%d, linger=%d\n", linger_opt.l_onoff, linger_opt.l_linger);
    } else {
        printf("  getsockopt SO_LINGER failed: %s\n", strerror(errno));
    }
}

void test_fuzzed_socket_options(int sock) {
    printf("=== Testing fuzzed socket options ===\n");
    
    // Fuzzed setsockopt calls with various levels and optnames
    struct {
        int level;
        int optname;
    } fuzz_opts[10];
    
    // Fill with fuzz data
    fuzz(fuzz_opts, sizeof(fuzz_opts));
    
    for (int i = 0; i < 10; i++) {
        char opt_buffer[256];
        fuzz(opt_buffer, sizeof(opt_buffer));
        
        printf("  Testing fuzzed setsockopt: level=%d, optname=%d\n", 
               fuzz_opts[i].level, fuzz_opts[i].optname);
        
        if (setsockopt(sock, fuzz_opts[i].level, fuzz_opts[i].optname, 
                      opt_buffer, sizeof(opt_buffer)) == 0) {
            printf("    Fuzzed setsockopt succeeded\n");
        } else {
            printf("    Fuzzed setsockopt failed: %s\n", strerror(errno));
        }
        
        // Try with different buffer sizes
        socklen_t fuzz_len;
        fuzz(&fuzz_len, sizeof(fuzz_len));
        fuzz_len = fuzz_len % 512; // Limit size
        
        if (setsockopt(sock, fuzz_opts[i].level, fuzz_opts[i].optname, 
                      opt_buffer, fuzz_len) == 0) {
            printf("    Fuzzed setsockopt with len %d succeeded\n", fuzz_len);
        } else {
            printf("    Fuzzed setsockopt with len %d failed: %s\n", fuzz_len, strerror(errno));
        }
        
        // Try getsockopt with fuzzed parameters
        char get_buffer[256];
        socklen_t get_len = sizeof(get_buffer);
        if (getsockopt(sock, fuzz_opts[i].level, fuzz_opts[i].optname, 
                      get_buffer, &get_len) == 0) {
            printf("    Fuzzed getsockopt succeeded, len=%d\n", get_len);
        } else {
            printf("    Fuzzed getsockopt failed: %s\n", strerror(errno));
        }
    }
}

void test_getpeername(int sock) {
    printf("=== Testing getpeername ===\n");
    
    struct sockaddr_storage addr;
    socklen_t addr_len = sizeof(addr);
    
    // Fill address with fuzz data first
    fuzz(&addr, sizeof(addr));
    
    if (getpeername(sock, (struct sockaddr*)&addr, &addr_len) == 0) {
        printf("  getpeername successful, addr_len: %d\n", addr_len);
    } else {
        printf("  getpeername failed: %s\n", strerror(errno));
    }
    
    // Also test getsockname
    addr_len = sizeof(addr);
    fuzz(&addr, sizeof(addr));
    if (getsockname(sock, (struct sockaddr*)&addr, &addr_len) == 0) {
        printf("  getsockname successful, addr_len: %d\n", addr_len);
    } else {
        printf("  getsockname failed: %s\n", strerror(errno));
    }
}

void test_mmap_operations() {
    printf("=== Testing mmap operations ===\n");
    
    size_t page_size = getpagesize();
    printf("  Page size: %zu\n", page_size);
    
    // Test anonymous mmap with fuzzed parameters
    int fuzz_prot, fuzz_flags;
    fuzz(&fuzz_prot, sizeof(fuzz_prot));
    fuzz(&fuzz_flags, sizeof(fuzz_flags));
    
    // Ensure some valid flags are set
    fuzz_flags |= MAP_PRIVATE | MAP_ANONYMOUS;
    fuzz_prot |= PROT_READ;
    
    void *addr = mmap(NULL, page_size, fuzz_prot, fuzz_flags, -1, 0);
    if (addr != MAP_FAILED) {
        printf("  Fuzzed anonymous mmap successful: %p\n", addr);
        
        // Write some fuzzed data
        char fuzz_data[256];
        fuzz(fuzz_data, sizeof(fuzz_data));
        memcpy(addr, fuzz_data, sizeof(fuzz_data));
        printf("  Fuzzed memory written successfully\n");
        
        // Test mprotect with fuzzed parameters
        int fuzz_mprotect_prot;
        fuzz(&fuzz_mprotect_prot, sizeof(fuzz_mprotect_prot));
        if (mprotect(addr, page_size, fuzz_mprotect_prot) == 0) {
            printf("  Fuzzed mprotect successful\n");
        } else {
            printf("  Fuzzed mprotect failed: %s\n", strerror(errno));
        }
        
        // Unmap
        if (munmap(addr, page_size) == 0) {
            printf("  munmap successful\n");
        } else {
            printf("  munmap failed: %s\n", strerror(errno));
        }
    } else {
        printf("  Fuzzed anonymous mmap failed: %s\n", strerror(errno));
    }
    
    // Test file-backed mmap with fuzzed data
    int fd = open("/tmp/test_mmap_fuzz", O_CREAT | O_RDWR | O_TRUNC, 0644);
    if (fd >= 0) {
        if (ftruncate(fd, page_size) == 0) {
            fuzz(&fuzz_prot, sizeof(fuzz_prot));
            fuzz(&fuzz_flags, sizeof(fuzz_flags));
            fuzz_flags |= MAP_SHARED; // Ensure valid flag
            fuzz_prot |= PROT_READ;
            
            addr = mmap(NULL, page_size, fuzz_prot, fuzz_flags, fd, 0);
            if (addr != MAP_FAILED) {
                printf("  Fuzzed file-backed mmap successful: %p\n", addr);
                
                // Write fuzzed data and sync
                char fuzz_file_data[128];
                fuzz(fuzz_file_data, sizeof(fuzz_file_data));
                memcpy(addr, fuzz_file_data, sizeof(fuzz_file_data));
                
                int fuzz_msync_flags;
                fuzz(&fuzz_msync_flags, sizeof(fuzz_msync_flags));
                if (msync(addr, page_size, fuzz_msync_flags) == 0) {
                    printf("  Fuzzed msync successful\n");
                } else {
                    printf("  Fuzzed msync failed: %s\n", strerror(errno));
                }
                
                munmap(addr, page_size);
            } else {
                printf("  Fuzzed file-backed mmap failed: %s\n", strerror(errno));
            }
        }
        close(fd);
        unlink("/tmp/test_mmap_fuzz");
    }
}

void test_splice_operations() {
    printf("=== Testing splice operations ===\n");
    
    int pipe_fds[2];
    if (pipe(pipe_fds) == 0) {
        printf("  Pipe created successfully\n");
        
        // Create a temporary file
        int file_fd = open("/tmp/test_splice_fuzz", O_CREAT | O_RDWR | O_TRUNC, 0644);
        if (file_fd >= 0) {
            char fuzz_data[256];
            fuzz(fuzz_data, sizeof(fuzz_data));
            write(file_fd, fuzz_data, sizeof(fuzz_data));
            lseek(file_fd, 0, SEEK_SET);
            
            // Test splice with fuzzed parameters
            size_t fuzz_len;
            int fuzz_flags;
            fuzz(&fuzz_len, sizeof(fuzz_len));
            fuzz(&fuzz_flags, sizeof(fuzz_flags));
            fuzz_len = fuzz_len % 512; // Limit size
            
            ssize_t bytes = splice(file_fd, NULL, pipe_fds[1], NULL, 
                                 fuzz_len, fuzz_flags);
            if (bytes > 0) {
                printf("  Fuzzed splice file->pipe: %zd bytes\n", bytes);
                
                // Test splice from pipe to another file
                int out_fd = open("/tmp/test_splice_out_fuzz", O_CREAT | O_WRONLY | O_TRUNC, 0644);
                if (out_fd >= 0) {
                    fuzz(&fuzz_flags, sizeof(fuzz_flags));
                    bytes = splice(pipe_fds[0], NULL, out_fd, NULL, bytes, fuzz_flags);
                    if (bytes > 0) {
                        printf("  Fuzzed splice pipe->file: %zd bytes\n", bytes);
                    } else {
                        printf("  Fuzzed splice pipe->file failed: %s\n", strerror(errno));
                    }
                    close(out_fd);
                    unlink("/tmp/test_splice_out_fuzz");
                }
            } else {
                printf("  Fuzzed splice file->pipe failed: %s\n", strerror(errno));
            }
            
            close(file_fd);
            unlink("/tmp/test_splice_fuzz");
        }
        
        // Test tee operation with fuzzed parameters
        int pipe2_fds[2];
        if (pipe(pipe2_fds) == 0) {
            char tee_data[64];
            fuzz(tee_data, sizeof(tee_data));
            write(pipe_fds[1], tee_data, sizeof(tee_data));
            
            size_t tee_len;
            int tee_flags;
            fuzz(&tee_len, sizeof(tee_len));
            fuzz(&tee_flags, sizeof(tee_flags));
            tee_len = tee_len % 128;
            
            ssize_t tee_bytes = tee(pipe_fds[0], pipe2_fds[1], tee_len, tee_flags);
            if (tee_bytes > 0) {
                printf("  Fuzzed tee operation: %zd bytes\n", tee_bytes);
            } else {
                printf("  Fuzzed tee operation failed: %s\n", strerror(errno));
            }
            close(pipe2_fds[0]);
            close(pipe2_fds[1]);
        }
        
        close(pipe_fds[0]);
        close(pipe_fds[1]);
    } else {
        printf("  Pipe creation failed: %s\n", strerror(errno));
    }
}

void test_epoll_operations() {
    printf("=== Testing epoll operations ===\n");
    
    // Create epoll instance with fuzzed flags
    int fuzz_flags;
    fuzz(&fuzz_flags, sizeof(fuzz_flags));
    
    int epoll_fd = epoll_create1(fuzz_flags);
    if (epoll_fd >= 0) {
        printf("  Fuzzed epoll_create1 successful: fd=%d\n", epoll_fd);
        
        // Create a pipe for testing
        int pipe_fds[2];
        if (pipe(pipe_fds) == 0) {
            // Add pipe read end to epoll with fuzzed event data
            struct epoll_event event;
            fuzz(&event, sizeof(event));
            event.data.fd = pipe_fds[0]; // Keep fd valid
            
            if (epoll_ctl(epoll_fd, EPOLL_CTL_ADD, pipe_fds[0], &event) == 0) {
                printf("  Fuzzed epoll_ctl ADD successful\n");
                
                // Write fuzzed data to pipe to trigger event
                char pipe_data[128];
                fuzz(pipe_data, sizeof(pipe_data));
                write(pipe_fds[1], pipe_data, sizeof(pipe_data));
                
                // Test epoll_pwait with fuzzed parameters
                struct epoll_event events[10];
                sigset_t sigmask;
                fuzz(&sigmask, sizeof(sigmask));
                
                int timeout;
                fuzz(&timeout, sizeof(timeout));
                timeout = timeout % 1000; // Limit timeout
                
                int nfds = epoll_pwait(epoll_fd, events, 10, timeout, &sigmask);
                if (nfds > 0) {
                    printf("  Fuzzed epoll_pwait returned %d events\n", nfds);
                    for (int i = 0; i < nfds; i++) {
                        printf("    Event %d: fd=%d, events=0x%x\n", 
                               i, events[i].data.fd, events[i].events);
                    }
                } else if (nfds == 0) {
                    printf("  Fuzzed epoll_pwait timeout\n");
                } else {
                    printf("  Fuzzed epoll_pwait failed: %s\n", strerror(errno));
                }
                
                // Test modifying the event with fuzzed data
                fuzz(&event, sizeof(event));
                event.data.fd = pipe_fds[0]; // Keep fd valid
                if (epoll_ctl(epoll_fd, EPOLL_CTL_MOD, pipe_fds[0], &event) == 0) {
                    printf("  Fuzzed epoll_ctl MOD successful\n");
                } else {
                    printf("  Fuzzed epoll_ctl MOD failed: %s\n", strerror(errno));
                }
                
                // Remove from epoll
                if (epoll_ctl(epoll_fd, EPOLL_CTL_DEL, pipe_fds[0], NULL) == 0) {
                    printf("  epoll_ctl DEL successful\n");
                } else {
                    printf("  epoll_ctl DEL failed: %s\n", strerror(errno));
                }
            } else {
                printf("  Fuzzed epoll_ctl ADD failed: %s\n", strerror(errno));
            }
            
            close(pipe_fds[0]);
            close(pipe_fds[1]);
        }
        
        close(epoll_fd);
    } else {
        printf("  Fuzzed epoll_create1 failed: %s\n", strerror(errno));
    }
}

void test_af_smc_comprehensive() {
    printf("=== Comprehensive AF_SMC testing ===\n");
    
    // Try to create AF_SMC socket
    int smc_sock = socket(AF_SMC, SOCK_STREAM, 0);
    if (smc_sock >= 0) {
        printf("  AF_SMC SOCK_STREAM socket created: fd=%d\n", smc_sock);
        
        // Test socket options on SMC socket
        test_socket_options(smc_sock);
        
        // Test fuzzed socket options
        test_fuzzed_socket_options(smc_sock);
        
        // Test getpeername (will likely fail as socket is not connected)
        test_getpeername(smc_sock);
        
        // Try to make socket non-blocking
        int flags = fcntl(smc_sock, F_GETFL, 0);
        if (flags >= 0) {
            if (fcntl(smc_sock, F_SETFL, flags | O_NONBLOCK) == 0) {
                printf("  Socket set to non-blocking mode\n");
            } else {
                printf("  Failed to set non-blocking mode: %s\n", strerror(errno));
            }
        }
        
        // Try binding to fixed address (0.0.0.0:12345)
        struct sockaddr_in addr;
        memset(&addr, 0, sizeof(addr));
        addr.sin_family = AF_INET;
        addr.sin_addr.s_addr = INADDR_ANY; // 0.0.0.0
        addr.sin_port = htons(12345); // Fixed port
        
        if (bind(smc_sock, (struct sockaddr*)&addr, sizeof(addr)) == 0) {
            printf("  bind() to 0.0.0.0:12345 successful\n");
            
            if (listen(smc_sock, 5) == 0) {
                printf("  listen() successful\n");
            } else {
                printf("  listen() failed: %s\n", strerror(errno));
            }
        } else {
            printf("  bind() to 0.0.0.0:12345 failed: %s\n", strerror(errno));
        }
        
        // Test connect to localhost (127.0.0.1:12345)
        int connect_sock = socket(AF_SMC, SOCK_STREAM, 0);
        if (connect_sock >= 0) {
            struct sockaddr_in connect_addr;
            memset(&connect_addr, 0, sizeof(connect_addr));
            connect_addr.sin_family = AF_INET;
            connect_addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK); // 127.0.0.1
            connect_addr.sin_port = htons(12345); // Fixed port
            
            if (connect(connect_sock, (struct sockaddr*)&connect_addr, sizeof(connect_addr)) == 0) {
                printf("  connect() to 127.0.0.1:12345 successful\n");
            } else {
                printf("  connect() to 127.0.0.1:12345 failed: %s\n", strerror(errno));
            }
            close(connect_sock);
        }
        
        // Test shutdown
        if (shutdown(smc_sock, SHUT_RDWR) == 0) {
            printf("  shutdown() successful\n");
        } else {
            printf("  shutdown() failed: %s\n", strerror(errno));
        }
        
        close(smc_sock);
    } else {
        printf("  AF_SMC socket creation failed: %s\n", strerror(errno));
    }
    
    // Try other socket types with AF_SMC
    printf("  Testing AF_SMC with SOCK_DGRAM:\n");
    smc_sock = socket(AF_SMC, SOCK_DGRAM, 0);
    if (smc_sock >= 0) {
        printf("    AF_SMC SOCK_DGRAM created: fd=%d\n", smc_sock);
        
        // Test fuzzed socket options on DGRAM socket
        test_fuzzed_socket_options(smc_sock);
        
        close(smc_sock);
    } else {
        printf("    AF_SMC SOCK_DGRAM failed: %s\n", strerror(errno));
    }
}

int main() {
    printf("Starting comprehensive AF_SMC domain fuzzing program\n");
    printf("===================================================\n");
    
    // Enumerate socket types for AF_SMC
    enumerate_socket_types();
    
    // Test mmap operations with fuzzing
    test_mmap_operations();
    
    // Test splice operations with fuzzing
    test_splice_operations();
    
    // Test epoll operations with fuzzing
    test_epoll_operations();
    
    // Comprehensive AF_SMC testing with fuzzing
    test_af_smc_comprehensive();
    
    // Additional edge case testing with fuzzing
    printf("\n=== Additional fuzzed edge case testing ===\n");
    
    // Test with fuzzed socket parameters
    printf("Testing fuzzed socket parameters:\n");
    int fuzz_domains[5], fuzz_types[5], fuzz_protocols[5];
    fuzz(fuzz_domains, sizeof(fuzz_domains));
    fuzz(fuzz_types, sizeof(fuzz_types));
    fuzz(fuzz_protocols, sizeof(fuzz_protocols));
    
    for (int i = 0; i < 5; i++) {
        test_socket_creation(fuzz_domains[i], fuzz_types[i], fuzz_protocols[i]);
    }
    
    // Test epoll with fuzzed parameters
    struct epoll_event events[1];
    sigset_t sigmask;
    fuzz(&sigmask, sizeof(sigmask));
    int fuzz_epoll_fd, fuzz_timeout;
    fuzz(&fuzz_epoll_fd, sizeof(fuzz_epoll_fd));
    fuzz(&fuzz_timeout, sizeof(fuzz_timeout));
    
    int result = epoll_pwait(fuzz_epoll_fd, events, 1, fuzz_timeout % 1000, &sigmask);
    printf("epoll_pwait with fuzzed fd %d: %d (%s)\n", fuzz_epoll_fd, result, strerror(errno));
    
    // Test mmap with fuzzed parameters
    size_t fuzz_size;
    int fuzz_prot, fuzz_flags, fuzz_fd;
    off_t fuzz_offset;
    fuzz(&fuzz_size, sizeof(fuzz_size));
    fuzz(&fuzz_prot, sizeof(fuzz_prot));
    fuzz(&fuzz_flags, sizeof(fuzz_flags));
    fuzz(&fuzz_fd, sizeof(fuzz_fd));
    fuzz(&fuzz_offset, sizeof(fuzz_offset));
    
    fuzz_size = fuzz_size % (1024 * 1024); // Limit size to 1MB
    void *addr = mmap(NULL, fuzz_size, fuzz_prot, fuzz_flags, fuzz_fd, fuzz_offset);
    if (addr == MAP_FAILED) {
        printf("Fuzzed mmap failed as expected: %s\n", strerror(errno));
    } else {
        printf("Fuzzed mmap unexpectedly succeeded\n");
        munmap(addr, fuzz_size);
    }
    
    // Test splice with fuzzed parameters
    int fuzz_fd_in, fuzz_fd_out;
    size_t fuzz_splice_len;
    int fuzz_splice_flags;
    fuzz(&fuzz_fd_in, sizeof(fuzz_fd_in));
    fuzz(&fuzz_fd_out, sizeof(fuzz_fd_out));
    fuzz(&fuzz_splice_len, sizeof(fuzz_splice_len));
    fuzz(&fuzz_splice_flags, sizeof(fuzz_splice_flags));
    
    fuzz_splice_len = fuzz_splice_len % 4096; // Limit size
    int invalid_result = splice(fuzz_fd_in, NULL, fuzz_fd_out, NULL, fuzz_splice_len, fuzz_splice_flags);
    printf("Fuzzed splice: %d (%s)\n", invalid_result, strerror(errno));
    
    printf("\n=== Fuzzing testing completed ===\n");
    return 0;
}

