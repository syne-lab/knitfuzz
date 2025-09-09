#define _GNU_SOURCE
#include <sys/socket.h>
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
#include <arpa/inet.h>
#include <time.h>
#include <pthread.h>

#define MAX_EVENTS 64
#define BUFFER_SIZE 4096
#define MAX_CLIENTS 100

struct client_info {
    int fd;
    time_t connect_time;
    int active;
};

static struct client_info clients[MAX_CLIENTS];
static int epoll_fd;
static int server_fd;
static volatile int running = 1;

void signal_handler(int sig) {
    printf("Received signal %d, shutting down gracefully...\n", sig);
    running = 0;
}

int set_nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL, 0);
    if (flags == -1) {
        perror("fcntl F_GETFL");
        return -1;
    }
    
    if (fcntl(fd, F_SETFL, flags | O_NONBLOCK) == -1) {
        perror("fcntl F_SETFL O_NONBLOCK");
        return -1;
    }
    
    return 0;
}

int add_client(int client_fd) {
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (!clients[i].active) {
            clients[i].fd = client_fd;
            clients[i].connect_time = time(NULL);
            clients[i].active = 1;
            printf("Added client %d to slot %d\n", client_fd, i);
            return i;
        }
    }
    return -1;
}

void remove_client(int client_fd) {
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (clients[i].active && clients[i].fd == client_fd) {
            clients[i].active = 0;
            printf("Removed client %d from slot %d\n", client_fd, i);
            break;
        }
    }
}

void handle_client_data(int client_fd) {
    char buffer[BUFFER_SIZE];
    ssize_t bytes_read;
    
    while ((bytes_read = read(client_fd, buffer, sizeof(buffer))) > 0) {
        printf("Received %zd bytes from client %d\n", bytes_read, client_fd);
        
        // Echo the data back to the client
        ssize_t bytes_written = write(client_fd, buffer, bytes_read);
        if (bytes_written != bytes_read) {
            if (bytes_written == -1) {
                if (errno != EAGAIN && errno != EWOULDBLOCK) {
                    perror("write");
                    return;
                }
            } else {
                printf("Partial write: %zd/%zd bytes\n", bytes_written, bytes_read);
            }
        }
        
        // Send additional response data
        char response[256];
        snprintf(response, sizeof(response), 
                "Server response: processed %zd bytes at %ld\n", 
                bytes_read, time(NULL));
        write(client_fd, response, strlen(response));
    }
    
    if (bytes_read == 0) {
        printf("Client %d disconnected\n", client_fd);
        epoll_ctl(epoll_fd, EPOLL_CTL_DEL, client_fd, NULL);
        remove_client(client_fd);
        close(client_fd);
    } else if (bytes_read == -1) {
        if (errno != EAGAIN && errno != EWOULDBLOCK) {
            perror("read");
            epoll_ctl(epoll_fd, EPOLL_CTL_DEL, client_fd, NULL);
            remove_client(client_fd);
            close(client_fd);
        }
    }
}

void handle_new_connection() {
    struct sockaddr_in client_addr;
    socklen_t client_len = sizeof(client_addr);
    int client_fd;
    
    while ((client_fd = accept(server_fd, (struct sockaddr*)&client_addr, &client_len)) > 0) {
        printf("New connection from %s:%d (fd=%d)\n", 
               inet_ntoa(client_addr.sin_addr), 
               ntohs(client_addr.sin_port), 
               client_fd);
        
        if (set_nonblocking(client_fd) == -1) {
            close(client_fd);
            continue;
        }
        
        // Set socket options for better performance
        int opt = 1;
        setsockopt(client_fd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
        setsockopt(client_fd, IPPROTO_TCP, TCP_NODELAY, &opt, sizeof(opt));
        
        // Set receive and send buffer sizes
        int buffer_size = 65536;
        setsockopt(client_fd, SOL_SOCKET, SO_RCVBUF, &buffer_size, sizeof(buffer_size));
        setsockopt(client_fd, SOL_SOCKET, SO_SNDBUF, &buffer_size, sizeof(buffer_size));
        
        // Add to epoll
        struct epoll_event event;
        event.events = EPOLLIN | EPOLLET; // Edge-triggered
        event.data.fd = client_fd;
        
        if (epoll_ctl(epoll_fd, EPOLL_CTL_ADD, client_fd, &event) == -1) {
            perror("epoll_ctl: client_fd");
            close(client_fd);
            continue;
        }
        
        if (add_client(client_fd) == -1) {
            printf("Maximum clients reached, closing connection\n");
            epoll_ctl(epoll_fd, EPOLL_CTL_DEL, client_fd, NULL);
            close(client_fd);
            continue;
        }
        
        // Send welcome message
        char welcome[256];
        snprintf(welcome, sizeof(welcome), 
                "Welcome! Server time: %ld\n", time(NULL));
        write(client_fd, welcome, strlen(welcome));
    }
    
    if (client_fd == -1) {
        if (errno != EAGAIN && errno != EWOULDBLOCK) {
            perror("accept");
        }
    }
}

void periodic_client_maintenance() {
    static time_t last_maintenance = 0;
    time_t now = time(NULL);
    
    if (now - last_maintenance < 30) { // Run every 30 seconds
        return;
    }
    
    last_maintenance = now;
    int active_clients = 0;
    
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (clients[i].active) {
            active_clients++;
            
            // Send keepalive message to long-running connections
            if (now - clients[i].connect_time > 60) {
                char keepalive[128];
                snprintf(keepalive, sizeof(keepalive), 
                        "Keepalive: connection active for %ld seconds\n", 
                        now - clients[i].connect_time);
                if (write(clients[i].fd, keepalive, strlen(keepalive)) == -1) {
                    if (errno != EAGAIN && errno != EWOULDBLOCK) {
                        printf("Client %d appears disconnected, cleaning up\n", clients[i].fd);
                        epoll_ctl(epoll_fd, EPOLL_CTL_DEL, clients[i].fd, NULL);
                        close(clients[i].fd);
                        clients[i].active = 0;
                        active_clients--;
                    }
                }
            }
        }
    }
    
    printf("Maintenance: %d active clients\n", active_clients);
}

int create_server_socket() {
    int sock_fd;
    struct sockaddr_in server_addr;
    
    // Try AF_SMC first, fallback to AF_INET
    sock_fd = socket(AF_SMC, SOCK_STREAM, 0);
    if (sock_fd == -1) {
        printf("AF_SMC not available, using AF_INET: %s\n", strerror(errno));
        sock_fd = socket(AF_INET, SOCK_STREAM, 0);
        if (sock_fd == -1) {
            perror("socket");
            return -1;
        }
    } else {
        printf("Using AF_SMC socket\n");
    }
    
    // Set socket options
    int opt = 1;
    if (setsockopt(sock_fd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)) == -1) {
        perror("setsockopt SO_REUSEADDR");
        close(sock_fd);
        return -1;
    }
    
    if (setsockopt(sock_fd, SOL_SOCKET, SO_REUSEPORT, &opt, sizeof(opt)) == -1) {
        printf("SO_REUSEPORT not supported: %s\n", strerror(errno));
    }
    
    // Set non-blocking
    if (set_nonblocking(sock_fd) == -1) {
        close(sock_fd);
        return -1;
    }
    
    // Bind to address
    memset(&server_addr, 0, sizeof(server_addr));
    server_addr.sin_family = AF_INET;
    server_addr.sin_addr.s_addr = INADDR_ANY;
    server_addr.sin_port = htons(12346); // Use different port than the test program
    
    if (bind(sock_fd, (struct sockaddr*)&server_addr, sizeof(server_addr)) == -1) {
        perror("bind");
        close(sock_fd);
        return -1;
    }
    
    if (listen(sock_fd, SOMAXCONN) == -1) {
        perror("listen");
        close(sock_fd);
        return -1;
    }
    
    printf("Server listening on port 12346\n");
    return sock_fd;
}

void *client_connector_thread(void *arg) {
    printf("Client connector thread started\n");
    
    while (running) {
        sleep(10); // Connect every 10 seconds
        
        int client_sock = socket(AF_INET, SOCK_STREAM, 0);
        if (client_sock == -1) {
            perror("client socket");
            continue;
        }
        
        struct sockaddr_in server_addr;
        memset(&server_addr, 0, sizeof(server_addr));
        server_addr.sin_family = AF_INET;
        server_addr.sin_addr.s_addr = inet_addr("127.0.0.1");
        server_addr.sin_port = htons(12345); // Connect to the test program's port
        
        if (connect(client_sock, (struct sockaddr*)&server_addr, sizeof(server_addr)) == 0) {
            printf("Connected to test program on port 12345\n");
            
            // Send some test data
            char test_data[256];
            snprintf(test_data, sizeof(test_data), 
                    "Test data from peer program at %ld\n", time(NULL));
            write(client_sock, test_data, strlen(test_data));
            
            // Read response
            char response[1024];
            ssize_t bytes = read(client_sock, response, sizeof(response) - 1);
            if (bytes > 0) {
                response[bytes] = '\0';
                printf("Received from test program: %s", response);
            }
        } else {
            printf("Failed to connect to test program: %s\n", strerror(errno));
        }
        
        close(client_sock);
    }
    
    return NULL;
}

int main() {
    printf("Starting AF_SMC peer server program\n");
    printf("===================================\n");
    
    // Set up signal handlers
    signal(SIGINT, signal_handler);
    signal(SIGTERM, signal_handler);
    signal(SIGPIPE, SIG_IGN);
    
    // Initialize client array
    memset(clients, 0, sizeof(clients));
    
    // Create server socket
    server_fd = create_server_socket();
    if (server_fd == -1) {
        return 1;
    }
    
    // Create epoll instance
    epoll_fd = epoll_create1(EPOLL_CLOEXEC);
    if (epoll_fd == -1) {
        perror("epoll_create1");
        close(server_fd);
        return 1;
    }
    
    // Add server socket to epoll
    struct epoll_event event;
    event.events = EPOLLIN;
    event.data.fd = server_fd;
    
    if (epoll_ctl(epoll_fd, EPOLL_CTL_ADD, server_fd, &event) == -1) {
        perror("epoll_ctl: server_fd");
        close(epoll_fd);
        close(server_fd);
        return 1;
    }
    
    // Start client connector thread
    pthread_t connector_thread;
    if (pthread_create(&connector_thread, NULL, client_connector_thread, NULL) != 0) {
        perror("pthread_create");
    }
    
    printf("Server ready, waiting for connections...\n");
    
    // Main event loop
    struct epoll_event events[MAX_EVENTS];
    
    while (running) {
        int nfds = epoll_wait(epoll_fd, events, MAX_EVENTS, 1000); // 1 second timeout
        
        if (nfds == -1) {
            if (errno == EINTR) {
                continue;
            }
            perror("epoll_wait");
            break;
        }
        
        for (int i = 0; i < nfds; i++) {
            if (events[i].data.fd == server_fd) {
                // New connection
                handle_new_connection();
            } else {
                // Client data
                if (events[i].events & (EPOLLERR | EPOLLHUP)) {
                    printf("Client %d error/hangup\n", events[i].data.fd);
                    epoll_ctl(epoll_fd, EPOLL_CTL_DEL, events[i].data.fd, NULL);
                    remove_client(events[i].data.fd);
                    close(events[i].data.fd);
                } else if (events[i].events & EPOLLIN) {
                    handle_client_data(events[i].data.fd);
                }
            }
        }
        
        // Periodic maintenance
        periodic_client_maintenance();
    }
    
    // Cleanup
    printf("Shutting down server...\n");
    
    // Cancel connector thread
    pthread_cancel(connector_thread);
    pthread_join(connector_thread, NULL);
    
    // Close all client connections
    for (int i = 0; i < MAX_CLIENTS; i++) {
        if (clients[i].active) {
            close(clients[i].fd);
        }
    }
    
    close(epoll_fd);
    close(server_fd);
    
    printf("Server shutdown complete\n");
    return 0;
}

