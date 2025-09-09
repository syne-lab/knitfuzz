def preprocess(content: str):
    code_start = content.find("```")
    fence_line_end = content.find("\n", code_start)
    code_end = content.find("```", fence_line_end)
    if code_start == -1 or fence_line_end == -1 or code_end == -1:
        return content
    return content[fence_line_end + 1 : code_end]


if __name__ == "__main__":
    print(
        preprocess("""
This is a test.
```
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>

int main(void) {
    int server_fd, client_fd;
    struct sockaddr_in server_address, client_address;
    socklen_t client_len = sizeof(client_address);

    // Create the server socket
    if ((server_fd = socket(AF_INET, SOCK_STREAM, 0)) == 0) {
        perror("socket failed");
        exit(EXIT_FAILURE);
    }

    // Set up the server address
    memset(&server_address, 0, sizeof(server_address));
    server_address.sin_family = AF_INET;
    server_address.sin_addr.s_addr = INADDR_ANY;
    server_address.sin_port = htons(1234);

    // Bind the socket to the address and port
    if (bind(server_fd, (struct sockaddr *)&server_address, sizeof(server_address)) < 0) {
        perror("bind failed");
        exit(EXIT_FAILURE);
    }

    // Listen for incoming connections
    if (listen(server_fd, 3) < 0) {
        perror("listen failed");
        exit(EXIT_FAILURE);
    }

    printf("Server listening on port %d...\n", server_address.sin_port);

    // Accept an incoming connection
    if ((client_fd = accept(server_fd, (struct sockaddr *)&client_address, &client_len)) < 0) {
        perror("accept failed");
        exit(EXIT_FAILURE);
    }

    printf("Client connected from %s:%d...\n", inet_ntoa(client_address.sin_addr), ntohs(client_address.sin_port));

    // Close the client socket
    close(client_fd);

    return 0;
}
```
""")
    )
