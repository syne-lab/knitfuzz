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
#include <signal.h>
#include <pthread.h>
#include <stdarg.h>

#ifndef AF_SMC
#define AF_SMC 43
#endif

#define MAX_EVENTS 10
#define BUFFER_SIZE 1024
#define TEST_PORT 12345
#define MAX_CONNECTIONS 10
#define RECONNECT_DELAY 5

struct connection_context {
    int fd;
    int id;
    struct sockaddr_in server_addr;
    time_t last_activity;
    int active;
};

struct client_manager {
    struct connection_context connections[MAX_CONNECTIONS];
    int epoll_fd;
    int running;
    pthread_mutex_t mutex;
};

static struct client_manager manager;

void print_log(const char *level, const char *format, ...) {
    time_t now;
    struct tm *tm_info;
    char timestamp[64];
    va_list args;
    
    time(&now);
    tm_info = localtime(&now);
    strftime(timestamp, sizeof(timestamp), "%Y-%m-%d %H:%M:%S", tm_info);
    
    printf("[%s] [%s] ", timestamp, level);
    
    va_start(args, format);
    vprintf(format, args);
    va_end(args);
    
    printf("\n");
    fflush(stdout);
}

void signal_handler(int sig) {
    print_log("INFO", "Received signal %d, shutting down gracefully", sig);
    manager.running = 0;
}

int create_smc_socket(void) {
    int fd = socket(AF_SMC, SOCK_STREAM, 0);
    if (fd < 0) {
        print_log("ERROR", "Failed to create AF_SMC socket: %s", strerror(errno));
        return -1;
    }
    
    // Set socket options
    int opt = 1;
    if (setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)) < 0) {
        print_log("WARN", "Failed to set SO_REUSEADDR: %s", strerror(errno));
    }
    
    if (setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE, &opt, sizeof(opt)) < 0) {
        print_log("WARN", "Failed to set SO_KEEPALIVE: %s", strerror(errno));
    }
    
    // Set non-blocking mode
    int flags = fcntl(fd, F_GETFL, 0);
    if (flags >= 0) {
        if (fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0) {
            print_log("WARN", "Failed to set non-blocking mode: %s", strerror(errno));
        }
    }
    
    return fd;
}

int connect_to_server(struct connection_context *conn) {
    if (conn->fd >= 0) {
        close(conn->fd);
    }
    
    conn->fd = create_smc_socket();
    if (conn->fd < 0) {
        return -1;
    }
    
    // Setup server address
    memset(&conn->server_addr, 0, sizeof(conn->server_addr));
    conn->server_addr.sin_family = AF_INET;
    conn->server_addr.sin_addr.s_addr = inet_addr("127.0.0.1");
    conn->server_addr.sin_port = htons(TEST_PORT);
    
    int result = connect(conn->fd, (struct sockaddr*)&conn->server_addr, sizeof(conn->server_addr));
    if (result < 0) {
        if (errno == EINPROGRESS) {
            print_log("INFO", "Connection %d in progress", conn->id);
            return 0; // Connection in progress
        } else {
            print_log("ERROR", "Connection %d failed: %s", conn->id, strerror(errno));
            close(conn->fd);
            conn->fd = -1;
            return -1;
        }
    }
    
    print_log("SUCCESS", "Connection %d established immediately", conn->id);
    conn->active = 1;
    conn->last_activity = time(NULL);
    return 0;
}

void handle_connection_data(struct connection_context *conn) {
    char buffer[BUFFER_SIZE];
    ssize_t bytes_received;
    
    // Try to receive data
    bytes_received = recv(conn->fd, buffer, sizeof(buffer) - 1, MSG_DONTWAIT);
    if (bytes_received > 0) {
        buffer[bytes_received] = '\0';
        print_log("DATA", "Connection %d received %zd bytes", conn->id, bytes_received);
        conn->last_activity = time(NULL);
        
        // Echo the data back
        ssize_t bytes_sent = send(conn->fd, buffer, bytes_received, MSG_DONTWAIT);
        if (bytes_sent > 0) {
            print_log("DATA", "Connection %d echoed %zd bytes", conn->id, bytes_sent);
        } else if (bytes_sent < 0 && errno != EAGAIN && errno != EWOULDBLOCK) {
            print_log("ERROR", "Connection %d send failed: %s", conn->id, strerror(errno));
        }
    } else if (bytes_received == 0) {
        print_log("INFO", "Connection %d closed by peer", conn->id);
        conn->active = 0;
    } else if (errno != EAGAIN && errno != EWOULDBLOCK) {
        print_log("ERROR", "Connection %d recv failed: %s", conn->id, strerror(errno));
        conn->active = 0;
    }
}

void send_test_data(struct connection_context *conn) {
    static int counter = 0;
    char test_message[256];
    
    snprintf(test_message, sizeof(test_message), 
             "Test message %d from connection %d at %ld", 
             counter++, conn->id, time(NULL));
    
    ssize_t bytes_sent = send(conn->fd, test_message, strlen(test_message), MSG_DONTWAIT);
    if (bytes_sent > 0) {
        print_log("DATA", "Connection %d sent test message (%zd bytes)", conn->id, bytes_sent);
        conn->last_activity = time(NULL);
    } else if (bytes_sent < 0 && errno != EAGAIN && errno != EWOULDBLOCK) {
        print_log("ERROR", "Connection %d test send failed: %s", conn->id, strerror(errno));
    }
}

void manage_connections(void) {
    struct epoll_event events[MAX_EVENTS];
    time_t last_test_send = 0;
    time_t now;
    
    while (manager.running) {
        now = time(NULL);
        
        // Check for epoll events
        int nfds = epoll_wait(manager.epoll_fd, events, MAX_EVENTS, 1000);
        if (nfds < 0) {
            if (errno == EINTR) continue;
            print_log("ERROR", "epoll_wait failed: %s", strerror(errno));
            break;
        }
        
        pthread_mutex_lock(&manager.mutex);
        
        // Handle epoll events
        for (int i = 0; i < nfds; i++) {
            struct connection_context *conn = (struct connection_context*)events[i].data.ptr;
            
            if (events[i].events & (EPOLLIN | EPOLLPRI)) {
                handle_connection_data(conn);
            }
            
            if (events[i].events & EPOLLOUT) {
                if (!conn->active) {
                    // Connection might have completed
                    int error = 0;
                    socklen_t len = sizeof(error);
                    if (getsockopt(conn->fd, SOL_SOCKET, SO_ERROR, &error, &len) == 0 && error == 0) {
                        print_log("SUCCESS", "Connection %d established", conn->id);
                        conn->active = 1;
                        conn->last_activity = time(NULL);
                    } else {
                        print_log("ERROR", "Connection %d failed: %s", conn->id, strerror(error));
                        conn->active = 0;
                    }
                }
            }
            
            if (events[i].events & (EPOLLHUP | EPOLLERR)) {
                print_log("INFO", "Connection %d disconnected (HUP/ERR)", conn->id);
                conn->active = 0;
            }
        }
        
        // Manage connection states and reconnections
        for (int i = 0; i < MAX_CONNECTIONS; i++) {
            struct connection_context *conn = &manager.connections[i];
            
            if (!conn->active && (now - conn->last_activity) >= RECONNECT_DELAY) {
                print_log("INFO", "Attempting to reconnect connection %d", conn->id);
                
                if (conn->fd >= 0) {
                    epoll_ctl(manager.epoll_fd, EPOLL_CTL_DEL, conn->fd, NULL);
                    close(conn->fd);
                    conn->fd = -1;
                }
                
                if (connect_to_server(conn) == 0) {
                    struct epoll_event ev;
                    ev.events = EPOLLIN | EPOLLOUT | EPOLLET;
                    ev.data.ptr = conn;
                    
                    if (epoll_ctl(manager.epoll_fd, EPOLL_CTL_ADD, conn->fd, &ev) == 0) {
                        print_log("INFO", "Connection %d added to epoll", conn->id);
                    } else {
                        print_log("ERROR", "Failed to add connection %d to epoll: %s", conn->id, strerror(errno));
                    }
                }
                conn->last_activity = now;
            }
        }
        
        // Send periodic test data
        if (now - last_test_send >= 10) {
            for (int i = 0; i < MAX_CONNECTIONS; i++) {
                if (manager.connections[i].active) {
                    send_test_data(&manager.connections[i]);
                }
            }
            last_test_send = now;
        }
        
        pthread_mutex_unlock(&manager.mutex);
    }
}

void initialize_manager(void) {
    memset(&manager, 0, sizeof(manager));
    manager.running = 1;
    pthread_mutex_init(&manager.mutex, NULL);
    
    manager.epoll_fd = epoll_create1(EPOLL_CLOEXEC);
    if (manager.epoll_fd < 0) {
        print_log("ERROR", "Failed to create epoll fd: %s", strerror(errno));
        exit(1);
    }
    
    // Initialize connections
    for (int i = 0; i < MAX_CONNECTIONS; i++) {
        manager.connections[i].id = i;
        manager.connections[i].fd = -1;
        manager.connections[i].active = 0;
        manager.connections[i].last_activity = time(NULL);
    }
    
    print_log("INFO", "Manager initialized with %d connection slots", MAX_CONNECTIONS);
}

void cleanup_manager(void) {
    print_log("INFO", "Cleaning up manager");
    
    pthread_mutex_lock(&manager.mutex);
    
    for (int i = 0; i < MAX_CONNECTIONS; i++) {
        if (manager.connections[i].fd >= 0) {
            close(manager.connections[i].fd);
            manager.connections[i].fd = -1;
        }
    }
    
    if (manager.epoll_fd >= 0) {
        close(manager.epoll_fd);
        manager.epoll_fd = -1;
    }
    
    pthread_mutex_unlock(&manager.mutex);
    pthread_mutex_destroy(&manager.mutex);
    
    print_log("INFO", "Cleanup completed");
}

int main(void) {
    print_log("INFO", "AF_SMC Client Peer Program Starting");
    print_log("INFO", "Will establish multiple connections to AF_SMC server on port %d", TEST_PORT);
    
    // Setup signal handlers
    signal(SIGINT, signal_handler);
    signal(SIGTERM, signal_handler);
    signal(SIGPIPE, SIG_IGN);
    
    // Initialize the connection manager
    initialize_manager();
    
    // Start initial connections
    print_log("INFO", "Starting initial connections");
    for (int i = 0; i < MAX_CONNECTIONS; i++) {
        struct connection_context *conn = &manager.connections[i];
        
        if (connect_to_server(conn) == 0 && conn->fd >= 0) {
            struct epoll_event ev;
            ev.events = EPOLLIN | EPOLLOUT | EPOLLET;
            ev.data.ptr = conn;
            
            if (epoll_ctl(manager.epoll_fd, EPOLL_CTL_ADD, conn->fd, &ev) == 0) {
                print_log("INFO", "Connection %d added to epoll", conn->id);
            } else {
                print_log("ERROR", "Failed to add connection %d to epoll: %s", conn->id, strerror(errno));
            }
        }
        
        // Small delay between connection attempts
        usleep(100000); // 100ms
    }
    
    print_log("INFO", "Entering main connection management loop");
    
    // Main connection management loop
    manage_connections();
    
    // Cleanup
    cleanup_manager();
    
    print_log("INFO", "AF_SMC Client Peer Program Terminated");
    return 0;
}

