import sys
 
from PySide6.QtCore import Qt, QTimer
from PySide6.QtNetwork import QAbstractSocket, QTcpSocket
from PySide6.QtWidgets import (
    QApplication, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)
 
HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 1234
 
COLORS = {"G": "#4c9a52", "Y": "#c9a227", "X": "#4a4a4d"}
 
# kody błędów z serwera -> tekst dla gracza
ERRORS = {
    "NICK_TAKEN": "Ten nick jest już zajęty, podaj inny",
    "NO_ROOM": "Nie ma już takiego pokoju",
    "NOT_HOST": "Nie możesz teraz rozpocząć gry",
    "NOT_IN_DICT": "Nie ma takiego słowa w słowniku",
    "ALREADY_USED": "To słowo już padło w tej rundzie",
    "ROUND_OVER": "Ta runda już się skończyła",
}
 
STYLE = """
QWidget { background: #18181a; color: white; font-size: 16px; }
QLineEdit, QListWidget { padding: 8px; border: 2px solid #4a4a4d; border-radius: 4px; }
QPushButton { padding: 10px; background: #3a3a3d; border-radius: 4px; }
QPushButton:hover { background: #4a4a4d; }
QPushButton:disabled { color: #77777a; background: #242426; }
"""
 
# ---------- stan klienta ----------
my_nick = ""
players = []        # gracze w pokoju, pierwszy może dać start
playing = False     # czy w pokoju trwa gra
round_nr = 0
seconds_left = 0
row = 0             # następny wolny wiersz tablicy
 
app = QApplication(sys.argv)
app.setStyleSheet(STYLE)
sock = QTcpSocket()
 
 
def send(line):
    sock.write((line + "\n").encode())
 
 
# ---------- ekran 1: nick ----------
nick_screen = QWidget()
nick_layout = QVBoxLayout(nick_screen)
nick_entry = QLineEdit()
nick_entry.setPlaceholderText("Twój nick")
nick_button = QPushButton("Dalej")
nick_error = QLabel()
 
nick_layout.addStretch()
nick_layout.addWidget(QLabel("Podaj nick:"))
nick_layout.addWidget(nick_entry)
nick_layout.addWidget(nick_button)
nick_layout.addWidget(nick_error)
nick_layout.addStretch()
 
 
def send_nick():
    global my_nick
    nick = nick_entry.text().strip()
    if not nick or " " in nick:
        nick_error.setText("Nick nie może być pusty ani mieć spacji")
        return
    if sock.state() == QAbstractSocket.UnconnectedState:
        sock.connectToHost(HOST, PORT)
    nick_error.setText("")
    my_nick = nick
    send(nick)
 
 
nick_button.clicked.connect(send_nick)
nick_entry.returnPressed.connect(send_nick)
 
 
# ---------- ekran 2: lobby ----------
lobby_screen = QWidget()
lobby_layout = QVBoxLayout(lobby_screen)
room_list = QListWidget()
join_button = QPushButton("Dołącz")
refresh_button = QPushButton("Odśwież")
room_name = QLineEdit()
room_name.setPlaceholderText("Nazwa nowego pokoju")
create_button = QPushButton("Utwórz")
lobby_error = QLabel()
 
lobby_buttons = QHBoxLayout()
lobby_buttons.addWidget(join_button)
lobby_buttons.addWidget(refresh_button)
create_row = QHBoxLayout()
create_row.addWidget(room_name)
create_row.addWidget(create_button)
 
lobby_layout.addWidget(QLabel("Pokoje:"))
lobby_layout.addWidget(room_list)
lobby_layout.addLayout(lobby_buttons)
lobby_layout.addLayout(create_row)
lobby_layout.addWidget(lobby_error)
 
 
def join_room():
    item = room_list.currentItem()
    if item:
        send("JOIN " + item.data(Qt.UserRole))
 
 
def create_room():
    name = room_name.text().strip()
    if not name or " " in name:
        lobby_error.setText("Nazwa nie może być pusta ani mieć spacji")
        return
    room_name.clear()
    send("CREATE " + name)
 
 
def show_rooms(parts):
    # LOBBY <ile> <id> <nazwa> <gracze> <0/1 czy gra> ...
    room_list.clear()
    for i in range(int(parts[1])):
        room_id, name, count, is_playing = parts[2 + i * 4 : 6 + i * 4]
        state = "trwa gra" if is_playing == "1" else "czeka"
        item = QListWidgetItem(f"{name}   graczy: {count}   {state}")
        item.setData(Qt.UserRole, room_id)
        room_list.addItem(item)
 
 
join_button.clicked.connect(join_room)
room_list.itemDoubleClicked.connect(join_room)
refresh_button.clicked.connect(lambda: send("LOBBY"))
create_button.clicked.connect(create_room)
room_name.returnPressed.connect(create_room)
 
 
# ---------- ekran 3: pokój ----------
room_screen = QWidget()
room_layout = QVBoxLayout(room_screen)
 
round_label = QLabel()
time_label = QLabel()
top_row = QHBoxLayout()
top_row.addWidget(round_label)
top_row.addStretch()
top_row.addWidget(time_label)
 
board_widget = QWidget()
board = QGridLayout(board_widget)
board.setSpacing(6)
board.setAlignment(Qt.AlignTop | Qt.AlignLeft)
scroll = QScrollArea()
scroll.setWidgetResizable(True)
scroll.setWidget(board_widget)
 
side_label = QLabel()       # gracze albo ranking
side_label.setAlignment(Qt.AlignTop)
side_label.setMinimumWidth(170)
middle_row = QHBoxLayout()
middle_row.addWidget(scroll, 1)
middle_row.addWidget(side_label)
 
word_entry = QLineEdit()
word_entry.setMaxLength(5)
word_entry.setPlaceholderText("Wpisz słowo i wciśnij Enter")
info_label = QLabel()       # wynik rundy, koniec gry
room_error = QLabel()
start_button = QPushButton("Start")
leave_button = QPushButton("Wyjdź")
room_buttons = QHBoxLayout()
room_buttons.addWidget(start_button)
room_buttons.addWidget(leave_button)
 
room_layout.addLayout(top_row)
room_layout.addLayout(middle_row, 1)
room_layout.addWidget(info_label)
room_layout.addWidget(word_entry)
room_layout.addWidget(room_error)
room_layout.addLayout(room_buttons)
 
 
def clear_board():
    global row
    while board.count():
        board.takeAt(0).widget().deleteLater()
    row = 0
 
 
def add_word(nick, word, marks):
    global row
    board.addWidget(QLabel(nick), row, 0)
    for i in range(5):
        tile = QLabel(word[i].upper())
        tile.setFixedSize(52, 52)
        tile.setAlignment(Qt.AlignCenter)
        tile.setStyleSheet(
            f"background: {COLORS[marks[i]]}; font-size: 26px; font-weight: bold; border-radius: 4px;"
        )
        board.addWidget(tile, row, i + 1)
    row += 1
 
 
def update_room():
    """Dopasowuje ekran do tego, czy trwa gra, czy czekamy."""
    word_entry.setEnabled(playing)
    im_first = bool(players) and players[0] == my_nick
    start_button.setEnabled(not playing and im_first and len(players) >= 2)
    if not playing:
        round_label.setText("Czekamy na start")
        time_label.setText("")
 
 
def show_ranking(parts):
    # RANK <ile> <nick> <punkty> <1/0 czy połączony> ...
    text = "Ranking:"
    for i in range(int(parts[1])):
        nick, points, online = parts[2 + i * 3 : 5 + i * 3]
        text += f"\n{nick}: {points}"
        if online == "0":
            text += " (rozłączony)"
    side_label.setText(text)
 
 
def send_word():
    word = word_entry.text().strip().lower()
    if len(word) != 5:
        room_error.setText("Słowo musi mieć 5 liter")
        return
    room_error.setText("")
    word_entry.clear()
    send(f"GUESS {round_nr} {word}")
 
 
def leave_room():
    send("LEAVE")
    send("LOBBY")
    stack.setCurrentWidget(lobby_screen)
 
 
def tick():
    global seconds_left
    if playing and seconds_left > 0:
        seconds_left -= 1
        time_label.setText(f"{seconds_left} s")
 
 
word_entry.returnPressed.connect(send_word)
start_button.clicked.connect(lambda: send("START"))
leave_button.clicked.connect(leave_room)
# przewijanie tablicy na dół po dodaniu słowa
scroll.verticalScrollBar().rangeChanged.connect(
    lambda _, bottom: scroll.verticalScrollBar().setValue(bottom)
)
 
timer = QTimer()            # tylko do wyświetlania, czas liczy serwer
timer.timeout.connect(tick)
timer.start(1000)
 
 
# ---------- wiadomości z serwera ----------
def handle(line):
    global players, playing, round_nr, seconds_left
    parts = line.split()
    if not parts:
        return
    cmd = parts[0]
 
    if cmd == "NICK_OK":
        stack.setCurrentWidget(lobby_screen)
        send("LOBBY")
 
    elif cmd == "LOBBY":
        show_rooms(parts)
 
    elif cmd == "ROOM":             # ROOM <id> <WAIT/GAME>
        playing = parts[2] == "GAME"
        players = []
        clear_board()
        side_label.setText("")
        info_label.setText("")
        room_error.setText("")
        lobby_error.setText("")
        update_room()
        stack.setCurrentWidget(room_screen)
 
    elif cmd == "PLAYERS":          # PLAYERS <ile> <nick> <nick> ...
        players = parts[2:]
        if not playing:
            side_label.setText("Gracze:\n" + "\n".join(players))
        update_room()
 
    elif cmd == "ROUND":            # ROUND <numer> <sekundy>
        playing = True
        round_nr = int(parts[1])
        seconds_left = int(parts[2])
        if round_nr == 1:
            info_label.setText("")
        room_error.setText("")
        clear_board()
        update_room()
        round_label.setText(f"Runda {round_nr}/5")
        time_label.setText(f"{seconds_left} s")
        word_entry.setFocus()
 
    elif cmd == "WORD":             # WORD <nick> <słowo> <GYXXG>
        add_word(parts[1], parts[2], parts[3])
 
    elif cmd == "RANK":
        show_ranking(parts)
 
    elif cmd == "ROUND_END":        # ROUND_END <numer> <hasło> <nick albo ->
        winner = "nikt nie odgadł" if parts[3] == "-" else f"punkt: {parts[3]}"
        info_label.setText(f"Runda {parts[1]}: hasło {parts[2].upper()}, {winner}")
 
    elif cmd == "GAME_END":
        playing = False
        info_label.setText("Koniec gry! Wyniki są w rankingu.")
        update_room()
 
    elif cmd == "ERR":
        text = ERRORS.get(parts[1], "Błąd: " + parts[1])
        if stack.currentWidget() == nick_screen:
            nick_error.setText(text)
        elif stack.currentWidget() == lobby_screen:
            lobby_error.setText(text)
        else:
            room_error.setText(text)
 
    else:
        print("serwer:", line)      # np. "Podaj nick"
 
 
def receive():
    while sock.canReadLine():
        handle(sock.readLine().data().decode(errors="replace").strip())
 
 
def connection_lost():
    global playing
    playing = False
    nick_error.setText("Brak połączenia z serwerem")
    stack.setCurrentWidget(nick_screen)
 
 
sock.readyRead.connect(receive)
sock.errorOccurred.connect(connection_lost)
 
# ---------- start ----------
stack = QStackedWidget()        # jedno okno, trzy ekrany
stack.addWidget(nick_screen)
stack.addWidget(lobby_screen)
stack.addWidget(room_screen)
stack.setWindowTitle("Słówka")
stack.resize(620, 560)
stack.show()
 
sock.connectToHost(HOST, PORT)
sys.exit(app.exec())
 