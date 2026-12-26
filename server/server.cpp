#include <arpa/inet.h>
#include <cstdio>
#include <cstdlib>
#include <sys/socket.h>
#include <thread>
#include <unistd.h>
#include <map>
#include <mutex>
#include <string>
#include <vector>
using namespace std;

map<int, string> nicks;
mutex mtx;

bool setNick(int fd, string nick)
{
    lock_guard<mutex> lock(mtx);
    for (auto para : nicks)
    {
        if (para.second == nick)
        {
            return false;
        }
    }
    nicks[fd] = nick;
    return true;
}

void removeNick(int fd)
{
    lock_guard<mutex> lock(mtx);
    nicks.erase(fd);
}

void sendMsg(int fd, string msg)
{
    msg += "\n";
    write(fd, msg.c_str(), msg.size());
}

struct Room{
    string name;
    vector<int> players;
    bool isPlaying;
};

map<int, Room> rooms;
int nextRoomId = 1;

int main(int, char **argv)
{
    sockaddr_in sa{};
    sa.sin_family = AF_INET;
    sa.sin_addr.s_addr = INADDR_ANY;
    sa.sin_port = htons(atoi(argv[1]));

    int serv = socket(AF_INET, SOCK_STREAM, 0);
    int one = 1;
    setsockopt(serv, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));

    if (bind(serv, (sockaddr *)&sa, sizeof(sa)) == -1)
    {
        perror("bind failed");
        return 1;
    }
    listen(serv, 10);
    printf("Server running on port %s\n", argv[1]);

    while (1)
    {
        int c = accept(serv, nullptr, nullptr);
        if (c == -1)
            continue;
        printf("%d connected\n", c);

        std::thread([c]{
        char buf[256];
        int cnt;
        bool maNick = false;

        sendMsg(c, "Podaj nick");
        while (!maNick && (cnt = read(c, buf, sizeof(buf))) > 0) {
            string msg(buf, cnt);
                while (!msg.empty() && (msg.back() == '\n' || msg.back() == '\r'))
        msg.pop_back();

        maNick = setNick(c, msg);
        if (maNick)
            sendMsg(c, "NICK_OK");
        else
            sendMsg(c, "ERR NICK_TAKEN");
        }

    while (maNick && (cnt = read(c, buf, sizeof(buf))) > 0) {
        printf("%d: %.*s", c, cnt, buf);
    }

removeNick(c);
printf("%d disconnected\n", c);
close(c); }).detach();
    }
}