#define _GNU_SOURCE
#include <sys/socket.h>
#include <sys/epoll.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <time.h>
#include "fuzz.h"

#ifndef AF_SMC
#define AF_SMC 43
#endif

#define MAX_EVENTS 10
#define BUFFER_SIZE 1024
#define TEST_PORT 12345
#define FUZZ_BUFFER_SIZE 4096

struct test_context {
    int server_fd;
    int client_fd;
    int epoll_fd;
    struct sockaddr_in addr;
    char fuzz_buffer[FUZZ_BUFFER_SIZE];
};

void print_error(const char *operation, int error_code) {
    printf("[ERROR] %s failed: %s (errno: %d)\n", operation, strerror(error_code), error_code);
}

void print_success(const char *operation) {
    printf("[SUCCESS] %s completed successfully\n", operation);
}

int test_socket_creation(int domain, int type, int protocol, const char *type_name) {
    printf("\n=== Testing socket creation: AF_SMC, %s ===\n", type_name);
    
    int fd = socket(domain, type, protocol);
    if (fd < 0) {
        print_error("socket()", errno);
        return -1;
    }
    
    print_success("socket() creation");
    printf("Created socket fd: %d\n", fd);
    
    close(fd);
    return 0;
}

void enumerate_socket_types(void) {
    printf("\n=== Enumerating AF_SMC Socket Types ===\n");
    
    // Test common socket types with AF_SMC
    int types[] = {SOCK_STREAM, SOCK_DGRAM, SOCK_SEQPACKET, SOCK_RAW};
    const char *type_names[] = {"SOCK_STREAM", "SOCK_DGRAM", "SOCK_SEQPACKET", "SOCK_RAW"};
    int num_types = sizeof(types) / sizeof(types[0]);
    
    for (int i = 0; i < num_types; i++) {
        test_socket_creation(AF_SMC, types[i], 0, type_names[i]);
    }
    
    // Test with different protocols
    printf("\n=== Testing AF_SMC with different protocols ===\n");
    for (int proto = 0; proto < 10; proto++) {
        int fd = socket(AF_SMC, SOCK_STREAM, proto);
        if (fd >= 0) {
            printf("AF_SMC SOCK_STREAM protocol %d: SUCCESS (fd: %d)\n", proto, fd);
            close(fd);
        } else {
            printf("AF_SMC SOCK_STREAM protocol %d: FAILED (%s)\n", proto, strerror(errno));
        }
    }
}

void test_fuzzed_setsockopt(int fd, struct test_context *ctx) {
    printf("\n=== Testing fuzzed setsockopt operations ===\n");
    
    // Fill fuzz buffer with random data
    fuzz(ctx->fuzz_buffer, FUZZ_BUFFER_SIZE);
    
    // Extract fuzzed values for multiple setsockopt calls
    int *fuzz_data = (int*)ctx->fuzz_buffer;
    
    // Test multiple setsockopt calls with fuzzed level and optname
    for (int i = 0; i < 20 && (i + 2) * sizeof(int) < FUZZ_BUFFER_SIZE; i += 2) {
        int level = fuzz_data[i];
        int optname = fuzz_data[i + 1];
        
        // Use various option value sizes and types
        int opt_val_int = fuzz_data[i % (FUZZ_BUFFER_SIZE/sizeof(int) - 1)];
        char opt_val_buf[256];
        fuzz(opt_val_buf, sizeof(opt_val_buf));
        
        printf("Testing setsockopt with level=%d, optname=%d\n", level, optname);
        
        // Test with integer option
        if (setsockopt(fd, level, optname, &opt_val_int, sizeof(opt_val_int)) == 0) {
            printf("setsockopt(level=%d, optname=%d, int_val=%d) SUCCESS\n", level, optname, opt_val_int);
        } else {
            printf("setsockopt(level=%d, optname=%d, int_val=%d) FAILED: %s\n", level, optname, opt_val_int, strerror(errno));
        }
        
        // Test with buffer option
        if (setsockopt(fd, level, optname, opt_val_buf, sizeof(opt_val_buf)) == 0) {
            printf("setsockopt(level=%d, optname=%d, buffer) SUCCESS\n", level, optname);
        } else {
            printf("setsockopt(level=%d, optname=%d, buffer) FAILED: %s\n", level, optname, strerror(errno));
        }
        
        // Test with zero-length option
        if (setsockopt(fd, level, optname, NULL, 0) == 0) {
            printf("setsockopt(level=%d, optname=%d, NULL, 0) SUCCESS\n", level, optname);
        } else {
            printf("setsockopt(level=%d, optname=%d, NULL, 0) FAILED: %s\n", level, optname, strerror(errno));
        }
    }
}

int setup_server_socket(struct test_context *ctx) {
    printf("\n=== Setting up AF_SMC server socket ===\n");
    
    ctx->server_fd = socket(AF_SMC, SOCK_STREAM, 0);
    if (ctx->server_fd < 0) {
        print_error("server socket()", errno);
        return -1;
    }
    print_success("server socket() creation");
    
    // Test fuzzed setsockopt operations
    test_fuzzed_setsockopt(ctx->server_fd, ctx);
    
    // Set standard socket options (non-fuzzed)
    int opt = 1;
    if (setsockopt(ctx->server_fd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)) < 0) {
        print_error("setsockopt(SO_REUSEADDR)", errno);
    } else {
        print_success("setsockopt(SO_REUSEADDR)");
    }
    
    // Try to set SO_REUSEPORT
    if (setsockopt(ctx->server_fd, SOL_SOCKET, SO_REUSEPORT, &opt, sizeof(opt)) < 0) {
        print_error("setsockopt(SO_REUSEPORT)", errno);
    } else {
        print_success("setsockopt(SO_REUSEPORT)");
    }
    
    // Setup address - fixed to any address (0.0.0.0) and fixed port
    memset(&ctx->addr, 0, sizeof(ctx->addr));
    ctx->addr.sin_family = AF_INET;
    ctx->addr.sin_addr.s_addr = INADDR_ANY;  // Fixed to 0.0.0.0
    ctx->addr.sin_port = htons(TEST_PORT);   // Fixed port
    
    // Bind socket
    if (bind(ctx->server_fd, (struct sockaddr*)&ctx->addr, sizeof(ctx->addr)) < 0) {
        print_error("bind()", errno);
        return -1;
    }
    print_success("bind()");
    
    // Listen
    if (listen(ctx->server_fd, 5) < 0) {
        print_error("listen()", errno);
        return -1;
    }
    print_success("listen()");
    
    return 0;
}

void test_socket_options(int fd, struct test_context *ctx) {
    printf("\n=== Testing socket options ===\n");
    
    // Test fuzzed setsockopt operations first
    test_fuzzed_setsockopt(fd, ctx);
    
    // Test various socket options
    int opt_val;
    socklen_t opt_len = sizeof(opt_val);
    
    // SO_TYPE
    if (getsockopt(fd, SOL_SOCKET, SO_TYPE, &opt_val, &opt_len) == 0) {
        printf("SO_TYPE: %d\n", opt_val);
        print_success("getsockopt(SO_TYPE)");
    } else {
        print_error("getsockopt(SO_TYPE)", errno);
    }
    
    // SO_DOMAIN
    opt_len = sizeof(opt_val);
    if (getsockopt(fd, SOL_SOCKET, SO_DOMAIN, &opt_val, &opt_len) == 0) {
        printf("SO_DOMAIN: %d\n", opt_val);
        print_success("getsockopt(SO_DOMAIN)");
    } else {
        print_error("getsockopt(SO_DOMAIN)", errno);
    }
    
    // SO_ERROR
    opt_len = sizeof(opt_val);
    if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &opt_val, &opt_len) == 0) {
        printf("SO_ERROR: %d\n", opt_val);
        print_success("getsockopt(SO_ERROR)");
    } else {
        print_error("getsockopt(SO_ERROR)", errno);
    }
    
    // Try setting SO_KEEPALIVE
    opt_val = 1;
    if (setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE, &opt_val, sizeof(opt_val)) == 0) {
        print_success("setsockopt(SO_KEEPALIVE)");
    } else {
        print_error("setsockopt(SO_KEEPALIVE)", errno);
    }
    
    // Try setting SO_SNDBUF
    opt_val = 8192;
    if (setsockopt(fd, SOL_SOCKET, SO_SNDBUF, &opt_val, sizeof(opt_val)) == 0) {
        print_success("setsockopt(SO_SNDBUF)");
    } else {
        print_error("setsockopt(SO_SNDBUF)", errno);
    }
    
    // Try setting SO_RCVBUF
    opt_val = 8192;
    if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &opt_val, sizeof(opt_val)) == 0) {
        print_success("setsockopt(SO_RCVBUF)");
    } else {
        print_error("setsockopt(SO_RCVBUF)", errno);
    }
}

void test_epoll_operations(struct test_context *ctx) {
    printf("\n=== Testing epoll operations ===\n");
    
    ctx->epoll_fd = epoll_create1(EPOLL_CLOEXEC);
    if (ctx->epoll_fd < 0) {
        print_error("epoll_create1()", errno);
        return;
    }
    print_success("epoll_create1()");
    
    struct epoll_event ev;
    struct epoll_event events[MAX_EVENTS];
    
    // Fill epoll_event with fuzzed data
    fuzz(&ev, sizeof(ev));
    ev.data.fd = ctx->server_fd;  // Keep fd valid
    
    if (epoll_ctl(ctx->epoll_fd, EPOLL_CTL_ADD, ctx->server_fd, &ev) < 0) {
        print_error("epoll_ctl(EPOLL_CTL_ADD)", errno);
    } else {
        print_success("epoll_ctl(EPOLL_CTL_ADD)");
    }
    
    // Test epoll_wait with timeout
    printf("Testing epoll_wait with 100ms timeout...\n");
    int nfds = epoll_wait(ctx->epoll_fd, events, MAX_EVENTS, 100);
    if (nfds < 0) {
        print_error("epoll_wait()", errno);
    } else {
        printf("epoll_wait() returned %d events\n", nfds);
        print_success("epoll_wait()");
    }
}

void test_message_operations(int fd, struct test_context *ctx) {
    printf("\n=== Testing message operations ===\n");
    
    char buffer[BUFFER_SIZE];
    struct iovec iov;
    struct msghdr msg;
    
    // Fill message structures with fuzzed data
    fuzz(&msg, sizeof(msg));
    fuzz(buffer, sizeof(buffer));
    fuzz(&iov, sizeof(iov));
    
    // Fix critical pointers and sizes to prevent crashes
    iov.iov_base = buffer;
    iov.iov_len = sizeof(buffer);
    
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    msg.msg_name = NULL;
    msg.msg_namelen = 0;
    msg.msg_control = NULL;
    msg.msg_controllen = 0;
    
    // Test sendmsg with fuzzed data
    ssize_t sent = sendmsg(fd, &msg, MSG_DONTWAIT);
    if (sent < 0) {
        print_error("sendmsg()", errno);
    } else {
        printf("sendmsg() sent %zd bytes\n", sent);
        print_success("sendmsg()");
    }
    
    // Test recvmsg with fuzzed buffer
    memset(buffer, 0, sizeof(buffer));
    ssize_t received = recvmsg(fd, &msg, MSG_DONTWAIT);
    if (received < 0) {
        print_error("recvmsg()", errno);
    } else {
        printf("recvmsg() received %zd bytes\n", received);
        print_success("recvmsg()");
    }
    
    // Test sendmmsg with fuzzed data
    struct mmsghdr mmsg[2];
    struct iovec iovecs[2];
    char buffers[2][BUFFER_SIZE];
    
    // Fill with fuzzed data
    fuzz(mmsg, sizeof(mmsg));
    fuzz(iovecs, sizeof(iovecs));
    fuzz(buffers, sizeof(buffers));
    
    // Fix critical pointers and sizes
    for (int i = 0; i < 2; i++) {
        iovecs[i].iov_base = buffers[i];
        iovecs[i].iov_len = BUFFER_SIZE;
        
        mmsg[i].msg_hdr.msg_iov = &iovecs[i];
        mmsg[i].msg_hdr.msg_iovlen = 1;
        mmsg[i].msg_hdr.msg_name = NULL;
        mmsg[i].msg_hdr.msg_namelen = 0;
        mmsg[i].msg_hdr.msg_control = NULL;
        mmsg[i].msg_hdr.msg_controllen = 0;
    }
    
    int sent_msgs = sendmmsg(fd, mmsg, 2, MSG_DONTWAIT);
    if (sent_msgs < 0) {
        print_error("sendmmsg()", errno);
    } else {
        printf("sendmmsg() sent %d messages\n", sent_msgs);
        print_success("sendmmsg()");
    }
}

void test_client_connection(struct test_context *ctx) {
    printf("\n=== Testing client connection ===\n");
    
    ctx->client_fd = socket(AF_SMC, SOCK_STREAM, 0);
    if (ctx->client_fd < 0) {
        print_error("client socket()", errno);
        return;
    }
    print_success("client socket() creation");
    
    // Test fuzzed setsockopt on client socket
    test_fuzzed_setsockopt(ctx->client_fd, ctx);
    
    // Set non-blocking mode
    int flags = fcntl(ctx->client_fd, F_GETFL, 0);
    if (flags >= 0) {
        if (fcntl(ctx->client_fd, F_SETFL, flags | O_NONBLOCK) < 0) {
            print_error("fcntl(F_SETFL, O_NONBLOCK)", errno);
        } else {
            print_success("fcntl(F_SETFL, O_NONBLOCK)");
        }
    }
    
    // Attempt to connect - fixed to localhost (127.0.0.1) and fixed port
    struct sockaddr_in server_addr;
    memset(&server_addr, 0, sizeof(server_addr));
    server_addr.sin_family = AF_INET;
    server_addr.sin_addr.s_addr = inet_addr("127.0.0.1");  // Fixed to localhost
    server_addr.sin_port = htons(TEST_PORT);               // Fixed port
    
    if (connect(ctx->client_fd, (struct sockaddr*)&server_addr, sizeof(server_addr)) < 0) {
        if (errno == EINPROGRESS) {
            printf("connect() in progress (non-blocking)\n");
            print_success("connect() initiated");
        } else {
            print_error("connect()", errno);
        }
    } else {
        print_success("connect()");
    }
    
    // Test socket options on client
    test_socket_options(ctx->client_fd, ctx);
    
    // Test message operations on client
    test_message_operations(ctx->client_fd, ctx);
}

void stress_test_socket_operations(struct test_context *ctx) {
    printf("\n=== Stress testing socket operations ===\n");
    
    // Create multiple sockets rapidly
    int sockets[100];
    int created = 0;
    
    for (int i = 0; i < 100; i++) {
        sockets[i] = socket(AF_SMC, SOCK_STREAM, 0);
        if (sockets[i] >= 0) {
            created++;
            // Test fuzzed setsockopt on each socket
            if (i % 10 == 0) {  // Test every 10th socket to avoid too much output
                test_fuzzed_setsockopt(sockets[i], ctx);
            }
        }
    }
    
    printf("Created %d AF_SMC sockets in stress test\n", created);
    
    // Close all created sockets
    for (int i = 0; i < 100; i++) {
        if (sockets[i] >= 0) {
            close(sockets[i]);
        }
    }
    
    printf("Closed all stress test sockets\n");
}

void cleanup_context(struct test_context *ctx) {
    printf("\n=== Cleanup ===\n");
    
    if (ctx->server_fd >= 0) {
        close(ctx->server_fd);
        printf("Closed server socket\n");
    }
    
    if (ctx->client_fd >= 0) {
        close(ctx->client_fd);
        printf("Closed client socket\n");
    }
    
    if (ctx->epoll_fd >= 0) {
        close(ctx->epoll_fd);
        printf("Closed epoll fd\n");
    }
}

int main(void) {
    printf("=== AF_SMC Socket Testing Program with Fuzzing ===\n");
    printf("Testing AF_SMC domain with various socket operations\n");
    
    struct test_context ctx = {-1, -1, -1, {0}, {0}};
    
    // Enumerate socket types
    enumerate_socket_types();
    
    // Setup server socket
    setup_server_socket(&ctx);
    
    // Test socket options on server
    if (ctx.server_fd >= 0) {
        test_socket_options(ctx.server_fd, &ctx);
    }
    
    // Test epoll operations
    test_epoll_operations(&ctx);
    
    // Test client connection
    test_client_connection(&ctx);
    
    // Test message operations on server socket
    if (ctx.server_fd >= 0) {
        test_message_operations(ctx.server_fd, &ctx);
    }
    
    // Stress test
    stress_test_socket_operations(&ctx);
    
    // Additional edge case testing with fuzzing
    printf("\n=== Edge case testing with fuzzing ===\n");
    
    // Test with invalid parameters
    int invalid_fd = socket(AF_SMC, -1, 0);
    if (invalid_fd < 0) {
        printf("socket(AF_SMC, -1, 0) correctly failed: %s\n", strerror(errno));
    } else {
        printf("socket(AF_SMC, -1, 0) unexpectedly succeeded: fd=%d\n", invalid_fd);
        close(invalid_fd);
    }
    
    // Test operations on closed socket with fuzzed data
    int temp_fd = socket(AF_SMC, SOCK_STREAM, 0);
    if (temp_fd >= 0) {
        close(temp_fd);
        
        // Try to use closed socket with fuzzed data
        char dummy_buf[256];
        fuzz(dummy_buf, sizeof(dummy_buf));
        
        struct iovec iov = {dummy_buf, sizeof(dummy_buf)};
        struct msghdr msg = {0};
        fuzz(&msg, sizeof(msg));
        msg.msg_iov = &iov;
        msg.msg_iovlen = 1;
        msg.msg_name = NULL;
        msg.msg_namelen = 0;
        msg.msg_control = NULL;
        msg.msg_controllen = 0;
        
        if (sendmsg(temp_fd, &msg, 0) < 0) {
            printf("sendmsg() on closed socket correctly failed: %s\n", strerror(errno));
        }
        
        if (recvmsg(temp_fd, &msg, 0) < 0) {
            printf("recvmsg() on closed socket correctly failed: %s\n", strerror(errno));
        }
    }
    
    // Final cleanup
    cleanup_context(&ctx);
    
    printf("\n=== Test completed ===\n");
    return 0;
}

