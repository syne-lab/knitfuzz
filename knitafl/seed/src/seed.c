#define _GNU_SOURCE
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>

#define PORT 8080

int main(int argc, char const *argv[]) {
  if (argc != 2) {
    printf("Usage: %s <loop_count>\n", argv[0]);
    return 1;
  }

  struct addrinfo res;
  res.ai_flags = 0;
  res.ai_family = AF_UNSPEC;
  res.ai_socktype = SOCK_STREAM;
  res.ai_protocol = 0;
  res.ai_addrlen = 0;
  res.ai_addr = (struct sockaddr *)0;
  res.ai_canonname = (char *)0;
  res.ai_next = (struct addrinfo *)0;
  char *canonname = malloc(256);
  strcpy(canonname, "www.example.com");
  res.ai_canonname = canonname;
  struct sockaddr_in *addr = malloc(sizeof(struct sockaddr_in));
  addr->sin_family = AF_INET;
  addr->sin_port = htons(PORT);
  addr->sin_addr.s_addr = INADDR_ANY;
  res.ai_addr = (struct sockaddr *)addr;
  res.ai_addrlen = sizeof(struct sockaddr_in);

  for (int loop_count = 0; loop_count < atoi(argv[1]); loop_count++) {
    for (int i = 0; i < sizeof(res); i++) {
      printf("%c", ((char *)&res)[i]);
    }
    for (int i = 0; i < sizeof(*addr); i++) {
      printf("%c", ((char *)addr)[i]);
    }
    for (int i = 0; i < strlen(canonname); i++) {
      printf("%c", canonname[i]);
    }
  }

  return 0;
}
