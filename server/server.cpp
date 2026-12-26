#include <arpa/inet.h>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <mutex>
#include <string>
#include <sys/socket.h>
#include <thread>
#include <unistd.h>
#include <vector>
using namespace std;

struct Room {
  string name;
  vector<int> players;
  bool playing = false;
};

map<int, string> nicks;   // fd -> nick
map<int, Room> rooms;     // id pokoju -> pokój
map<int, int> playerRoom; // fd gracza -> id pokoju (brak wpisu = lobby)
int nextRoomId = 1;
mutex mtx; // pilnuje wszystkich zmiennych powyżej

void sendMsg(int fd, string msg) {
  msg += "\n";
  write(fd, msg.c_str(), msg.size());
}

// ---------- nicki ----------

// true = nick zapisany, false = zajęty
bool setNick(int fd, string nick) {
  lock_guard<mutex> lock(mtx);
  for (auto &para : nicks)
    if (para.second == nick)
      return false;
  nicks[fd] = nick;
  return true;
}

void removeNick(int fd) {
  lock_guard<mutex> lock(mtx);
  nicks.erase(fd);
}

// ---------- pomocnicze: NIE blokują mtx, robi to ten, kto je woła ----------

string lobbyMsg() {
  string msg = "LOBBY " + to_string(rooms.size());
  for (auto &para : rooms) {
    Room &r = para.second;
    msg += " " + to_string(para.first) + " " + r.name + " " + to_string(r.players.size());
    msg += r.playing ? " 1" : " 0";
  }
  return msg;
}

// lista pokoi do wszystkich w lobby
void broadcastLobby() {
  string msg = lobbyMsg();
  for (auto &para : nicks)
    if (playerRoom.count(para.first) == 0)
      sendMsg(para.first, msg);
}

// lista graczy do wszystkich w pokoju
void broadcastPlayers(Room &r) {
  string msg = "PLAYERS " + to_string(r.players.size());
  for (int fd : r.players)
    msg += " " + nicks[fd];
  for (int fd : r.players)
    sendMsg(fd, msg);
}

void enterRoom(int fd, int id) {
  Room &r = rooms[id];
  r.players.push_back(fd);
  playerRoom[fd] = id;
  sendMsg(fd, "ROOM " + to_string(id) + (r.playing ? " GAME" : " WAIT"));
  broadcastPlayers(r);
  broadcastLobby();
}

// komendy blokujace mutex

void sendLobby(int fd) {
  lock_guard<mutex> lock(mtx);
  sendMsg(fd, lobbyMsg());
}

void createRoom(int fd, string name) {
  lock_guard<mutex> lock(mtx);
  if (playerRoom.count(fd) || name.empty() || name.find(' ') != string::npos)
    return;
  int id = nextRoomId++;
  rooms[id].name = name;
  enterRoom(fd, id);
}

void joinRoom(int fd, int id) {
  lock_guard<mutex> lock(mtx);
  if (playerRoom.count(fd))
    return;
  if (rooms.count(id) == 0) {
    sendMsg(fd, "ERR NO_ROOM");
    return;
  }
  enterRoom(fd, id);
}

void leaveRoom(int fd) {
  lock_guard<mutex> lock(mtx);
  if (playerRoom.count(fd) == 0)
    return;
  int id = playerRoom[fd];
  playerRoom.erase(fd);

  vector<int> &p = rooms[id].players;
  for (size_t i = 0; i < p.size(); i++)
    if (p[i] == fd) {
      p.erase(p.begin() + i);
      break;
    }

  if (p.empty())
    rooms.erase(id);
  else
    broadcastPlayers(rooms[id]);
  broadcastLobby();
}

// rozpoznaje komendę i woła właściwą funkcję
void handleLine(int fd, string line) {
  printf("%d: %s\n", fd, line.c_str());
  if (line == "LOBBY")
    sendLobby(fd);
  else if (line.substr(0, 7) == "CREATE ")
    createRoom(fd, line.substr(7));
  else if (line.substr(0, 5) == "JOIN ")
    joinRoom(fd, atoi(line.substr(5).c_str()));
  else if (line == "LEAVE")
    leaveRoom(fd);
  else
    sendMsg(fd, "ERR UNKNOWN_COMMAND");
}

int main(int argc, char **argv) {
  if (argc < 2) {
    printf("Uzycie: ./server PORT\n");
    return 1;
  }
  signal(SIGPIPE, SIG_IGN); // write do rozłączonego gracza nie zabije serwera

  sockaddr_in sa{};
  sa.sin_family = AF_INET;
  sa.sin_addr.s_addr = INADDR_ANY;
  sa.sin_port = htons(atoi(argv[1]));

  int serv = socket(AF_INET, SOCK_STREAM, 0);
  int one = 1;
  setsockopt(serv, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));

  if (::bind(serv, (sockaddr *)&sa, sizeof(sa)) == -1) {
    perror("bind failed");
    return 1;
  }
  listen(serv, 10);
  printf("Server running on port %s\n", argv[1]);

  while (1) {
    int c = accept(serv, nullptr, nullptr);
    if (c == -1)
      continue;
    printf("%d connected\n", c);

    std::thread([c] {
      char buf[256];
      int cnt;
      bool maNick = false;
      string data; // odebrane, jeszcze nieprzetworzone

      sendMsg(c, "Podaj nick");
      while ((cnt = read(c, buf, sizeof(buf))) > 0) {
        data.append(buf, cnt);

        size_t pos;
        while ((pos = data.find('\n')) != string::npos) {
          string line = data.substr(0, pos);
          data.erase(0, pos + 1);

          if (maNick) {
            handleLine(c, line);
          } else if (line.empty() || line.find(' ') != string::npos) {
            sendMsg(c, "ERR BAD_NICK");
          } else {
            maNick = setNick(c, line);
            sendMsg(c, maNick ? "NICK_OK" : "ERR NICK_TAKEN");
          }
        }
      }

      leaveRoom(c); // najpierw pokój, potem nick
      removeNick(c);
      printf("%d disconnected\n", c);
      close(c);
    }).detach();
  }
}