#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/epoll.h>
#include <sys/types.h>
#include <netdb.h>
#include <time.h>
#include <unistd.h>
#include <signal.h>
#define MAX_EVENTS 10
#define MAX_MSGS 10
int main() {
        // Create a socket
    int sockfd = socket(AF_INET, SOCK_STREAM, 0);
    if (sockfd == -1) {
            perror("Socket creation failed");
        exit(EXIT_FAILURE);
    }
    // Create epoll instance
    int epfd = epoll_create1(0);
    if (epfd == -1) {
            perror("Failed to create epoll instance");
        exit(EXIT_FAILURE);
    }
    struct epoll_event ev;
    ev.events = EPOLLIN;
    ev.data.fd = sockfd;
    // Add sockfd to epoll monitoring
    if (epoll_ctl(epfd, EPOLL_CTL_ADD, sockfd, &ev) == -1) {
            perror("Failed to add sockfd to epoll monitoring");
        exit(EXIT_FAILURE);
    }
    // Prepare epoll_wait parameters
    struct epoll_event events[MAX_EVENTS];
    // Wait for events using epoll_pwait2
    if (epoll_pwait2(epfd, events, MAX_EVENTS, NULL, NULL) == -1) {
            perror("epoll_pwait2 failed");
        exit(EXIT_FAILURE);
    }
    // Listen on the socket
    if (listen(sockfd, 5) == -1) {
            perror("Listen failed");
        exit(EXIT_FAILURE);
    }
    // Get error message for a given error code
    const char *error_msg = gai_strerror(EAI_FAIL);
    printf("Error message: %s\
", error_msg);
    // Clean up
    close(sockfd);
    close(epfd);
    return 0;
}
