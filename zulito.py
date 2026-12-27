import hashlib, calendar, sys, os, json, math, random, time, shutil, ctypes, winreg, tempfile
from ctypes import wintypes
from extras import Extras
from PySide6.QtCore import Qt, QTimer, QUrl, QPointF, QRectF, QSize, QObject, QEvent
from PySide6.QtGui import *
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import *
from PySide6.QtMultimedia import QMediaPlayer, QVideoSink

u = ctypes.windll.user32
u.FindWindowW.restype = u.FindWindowExW.restype = wintypes.HWND
u.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
u.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.DWORD, wintypes.BYTE, wintypes.DWORD]
u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
u.GetForegroundWindow.restype = wintypes.HWND
u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
u.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int]*4 + [wintypes.UINT]

DATA = os.path.join(os.environ["APPDATA"], "ZulitoStore")
LIB = os.path.join(DATA, "biblioteca"); os.makedirs(LIB, exist_ok=True)
CFG = os.path.join(DATA, "config.json")
BUILTIN = {"Neve": "#12213f", "Nuvens": "#3b78b8", "Aurora": "#06151c", "Estrelas": "#070b1f", "Ondas": "#04364a"}
IMG, VID = (".png", ".jpg", ".jpeg", ".bmp", ".webp"), (".mp4", ".webm", ".mov", ".mkv", ".avi")

PACK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wallpapers")
CHAVE = "33f19ccd2727e5e7787b554d037711a76fc15f4ba761cf8441beca328452a8c1"
FPS = ["30", "60", "144", "240", "280"]

def e_vip(cfg): return hashlib.sha256(cfg.get("key", "").strip().upper().encode()).hexdigest() == CHAVE
def intervalo(cfg):
    try:
        fps = int(cfg.get("fps", 60))
    except (TypeError, ValueError):
        fps = 60
    limite = 280 if e_vip(cfg) else 60
    return max(1, round(1000 / max(1, min(fps, limite))))

LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")

def load():
    defaults = {"wall": "Neve", "clock": True, "cal": False, "fav": [],
                "rotate": False, "cor": "#FFB800", "fps": 60, "zoom": 100,
                "minutos": 5, "qualidade": "Bom", "desktop_widgets": True, "desktop_note": "Bem-vindo à Zulito Store"}
    try:
        with open(CFG, encoding="utf-8") as ficheiro:
            saved = json.load(ficheiro)
        if isinstance(saved, dict):
            defaults.update(saved)
    except (OSError, ValueError, TypeError):
        pass
    if not isinstance(defaults.get("fav"), list):
        defaults["fav"] = []
    defaults["fav"] = [x for x in defaults["fav"] if isinstance(x, str)]
    if not isinstance(defaults.get("wall"), str) or (
        defaults["wall"] not in BUILTIN and not os.path.isfile(defaults["wall"])
    ):
        defaults["wall"] = "Neve"
    for key, fallback, low, high in (("zoom", 100, 100, 200),
                                      ("minutos", 5, 1, 180),
                                      ("fps", 60, 1, 280)):
        try:
            defaults[key] = max(low, min(high, int(defaults.get(key, fallback))))
        except (TypeError, ValueError):
            defaults[key] = fallback
    if defaults.get("qualidade") not in ("Fraco", "Bom", "Forte"):
        defaults["qualidade"] = "Bom"
    if not isinstance(defaults.get("cor"), str) or not __import__("re").fullmatch(r"#[0-9a-fA-F]{6}", defaults["cor"]):
        defaults["cor"] = "#FFB800"
    if not isinstance(defaults.get("key"), str):
        defaults["key"] = ""
    return defaults

def workerw():
    """Janela do Windows que fica atrás dos ícones (Win10, Win11 e 24H2)."""
    progman = u.FindWindowW("Progman", None)
    u.SendMessageTimeoutW(progman, 0x052C, 0xD, 1, 0, 1000, None)
    filho = u.FindWindowExW(progman, None, "WorkerW", None)
    if filho: return filho
    found = []
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        if u.FindWindowExW(h, None, "SHELLDLL_DefView", None):
            w = u.FindWindowExW(None, h, "WorkerW", None)
            if w: found.append(w)
        return True
    u.EnumWindows(each, 0)
    return found[0] if found else (u.FindWindowExW(progman, None, "WorkerW", None) or progman)

class Wall(QWidget):
    def __init__(s, cfg):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool)
        s.cfg, s.frame, s.movie = cfg, None, None
        s.sink = QVideoSink(); s.player = QMediaPlayer()
        s.player.setVideoSink(s.sink); s.player.setLoops(QMediaPlayer.Loops.Infinite)
        s.sink.videoFrameChanged.connect(s.on_frame)
        s.dots = [(random.random(), random.random(), random.uniform(.3, 1)) for _ in range(160)]
        s.timer = QTimer(s); s.timer.setTimerType(Qt.PreciseTimer); s.timer.timeout.connect(s.update); s.timer.start(intervalo(cfg))

    def attach(s):
        s.winId(); s.show()
        hwnd = int(s.winId()); m = u.GetSystemMetrics
        alvo = workerw()
        progman = u.FindWindowW("Progman", None)
        filho = u.FindWindowExW(progman, None, "WorkerW", None)
        x, y = -m(76), -m(77)
        if filho:  # Windows 11 24H2 ou mais recente
            icones = u.FindWindowExW(progman, None, "SHELLDLL_DefView", None)
            u.SetWindowLongW(hwnd, -16, 0x50000000)  # janela filha e visível
            u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x80000)
            u.SetLayeredWindowAttributes(hwnd, 0, 255, 2)
            u.SetParent(hwnd, progman)
            u.SetWindowPos(hwnd, icones, x, y, m(0), m(1), 0x0050)
            u.SetWindowPos(filho, hwnd, 0, 0, 0, 0, 0x0013)
        else:
            u.SetParent(hwnd, alvo)
            u.SetWindowPos(hwnd, None, x, y, m(0), m(1), 0x0050)

    def calendario(s, p, W, H):
        d = time.localtime(); c = calendar.monthcalendar(d.tm_year, d.tm_mon)
        x, y, q = 40, H-70-34*(len(c)+1), 38
        p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 120))
        p.drawRoundedRect(QRectF(x-14, y-14, q*7+28, 34*(len(c)+1)+28), 14, 14)
        p.setFont(QFont("Segoe UI", 11))
        for r, sem in enumerate([list("STQQSSD")] + c):
            for i, n in enumerate(sem):
                caixa = QRectF(x+i*q, y+r*34, q, 30)
                if r and n == d.tm_mday:
                    p.setPen(Qt.NoPen); p.setBrush(QColor(s.cfg["cor"])); p.drawRoundedRect(caixa, 8, 8)
                if n: p.setPen(QColor("white")); p.drawText(caixa, Qt.AlignCenter, str(n))

    def on_frame(s, f):
        image = f.toImage()
        if not image.isNull():
            s.frame = image
            s.update()

    def set_wall(s, w):
        s.player.stop(); s.frame = s.movie = None
        low = w.lower()
        if low.endswith(VID): s.player.setSource(QUrl.fromLocalFile(w)); s.player.play()
        elif low.endswith(".gif"): s.movie = QMovie(w); s.movie.start()
        elif low.endswith(IMG):
            q = s.cfg.get("qualidade", "Bom")
            reader = QImageReader(w)
            screen = QApplication.primaryScreen()
            if q != "Forte" and screen:
                target = screen.size() * screen.devicePixelRatio()
                if q == "Fraco":
                    target = target / 2
                reader.setScaledSize(target)
            s.frame = reader.read()

    def paintEvent(s, _):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform, s.cfg.get("qualidade", "Bom") != "Fraco")
        W, H, t, name = s.width(), s.height(), time.time(), s.cfg["wall"]
        p.fillRect(s.rect(), QColor(BUILTIN.get(name, "#000")))
        img = s.movie.currentImage() if s.movie else s.frame
        if img is not None and not img.isNull():
            k = max(W/img.width(), H/img.height()) * s.cfg.get("zoom", 100) / 100
            w, h = img.width()*k, img.height()*k
            p.drawImage(QRectF((W-w)/2, (H-h)/2, w, h), img)
        p.setPen(Qt.NoPen)
        if name == "Estrelas":
            for x, y, z in s.dots:
                p.setBrush(QColor(255, 255, 255, int(120+120*math.sin(t*2*z+x*40))))
                p.drawEllipse(QPointF(x*W, y*H), 2.5*z, 2.5*z)
        elif name == "Ondas":
            for i in range(5):
                path = QPainterPath(QPointF(0, H))
                for x in range(0, W+41, 40):
                    path.lineTo(x, H*(.5+i*.09) + math.sin(x/160+t*(.6+i*.15)+i)*26)
                path.lineTo(W, H); p.setBrush(QColor(40, 190, 220, 45)); p.drawPath(path)
        if name == "Neve":
            for x, y, z in s.dots:
                p.setBrush(QColor(255, 255, 255, int(220*z)))
                p.drawEllipse(QPointF(x*W + math.sin(t+y*9)*20, (y*H + t*40*z) % H), 3*z, 3*z)
        elif name == "Nuvens":
            for x, y, z in s.dots[:14]:
                cx, cy = (x*W + t*18*z) % (W+500) - 250, y*H*.8
                p.setBrush(QColor(255, 255, 255, 45))
                for i in range(6):
                    p.drawEllipse(QPointF(cx+i*45*z, cy-math.sin(i*.6)*50*z), 70*z, 50*z)
        elif name == "Aurora":
            for i, c in enumerate(("#3de8a0", "#35b7e8", "#8b5cf6")):
                path = QPainterPath(QPointF(0, H))
                for x in range(0, W+41, 40):
                    path.lineTo(x, H*(.35+i*.12) + math.sin(x/230+t*.5+i*2)*H*.09)
                path.lineTo(W, H)
                col = QColor(c); col.setAlpha(55); p.setBrush(col); p.drawPath(path)
        if s.cfg["cal"]: s.calendario(p, W, H)
        if s.cfg["clock"]:
            p.setPen(QColor("white"))
            p.setFont(QFont("Segoe UI", max(30, H//18), QFont.Light))
            p.drawText(QRectF(0, H*.08, W-60, H*.12), Qt.AlignRight, time.strftime("%H:%M"))
            dias = "Segunda Terça Quarta Quinta Sexta Sábado Domingo".split()
            p.setFont(QFont("Segoe UI", max(12, H//70)))
            d = time.localtime()
            p.drawText(QRectF(0, H*.2, W-66, H*.05), Qt.AlignRight, f"{dias[d.tm_wday]}, {time.strftime('%d/%m/%Y')}")

STYLE = """
QWidget{color:#F7F2FF;font:10.5pt 'Segoe UI';background:transparent;selection-background-color:COR;selection-color:#211638}
App{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #2D2057,stop:0.55 #21163F,stop:1 #160F2B)}
QMenu,QComboBox QAbstractItemView,QFileDialog{background:#2D2057;color:#F7F2FF;border:1px solid #59418A;border-radius:10px;padding:6px}
QPushButton,QLineEdit,QComboBox{background:rgba(255,255,255,12);border:1px solid rgba(255,255,255,25);border-radius:13px;padding:10px 17px;min-height:20px}
QPushButton{font-weight:600}
QPushButton:hover{background:rgba(255,176,0,24);border-color:COR}
QPushButton:disabled{color:#766C88;background:rgba(255,255,255,5)}
QLineEdit:focus,QComboBox:focus{border:1px solid COR;background:rgba(255,255,255,16)}
QPushButton#main{background:COR;color:#211638;border:0;font-weight:800}
QPushButton#main:hover{background:#FFC94A}
QListWidget{background:rgba(12,8,25,100);border:1px solid rgba(255,255,255,14);border-radius:20px;padding:10px;outline:0}
QListWidget::item{border-radius:13px;padding:7px;border:2px solid transparent}
QListWidget::item:hover{background:rgba(255,255,255,13)}
QListWidget::item:selected{border-color:COR;background:rgba(255,176,0,18);color:white}
QListWidget#menu{font-size:12pt;padding:14px 10px}
QListWidget#menu::item{padding:13px 14px;margin:3px 0}
QListWidget#menu::item:selected{background:COR;color:#211638;font-weight:800}
QFrame#card{background:rgba(43,31,72,190);border:1px solid rgba(255,255,255,22);border-radius:22px}
QPushButton#nav{background:transparent;border:1px solid transparent;border-radius:12px;padding:9px 15px;color:#C9BEDD}
QPushButton#nav:hover{background:rgba(255,255,255,10);color:white}
QPushButton#nav:checked{background:COR;color:#211638;font-weight:800}
QPushButton#atalho{text-align:left;padding:18px 22px;border-radius:17px;background:rgba(255,255,255,9);border:1px solid rgba(255,255,255,18)}
QPushButton#atalho:hover{background:rgba(255,176,0,17);border-color:COR}
QPushButton#mini{padding:4px;border-radius:16px}
QPushButton:pressed{background:rgba(255,255,255,25)}
QScrollBar:vertical{background:transparent;width:10px;margin:4px}
QScrollBar::handle:vertical{background:rgba(255,176,0,110);border-radius:5px;min-height:40px}
QScrollBar::handle:vertical:hover{background:COR}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QSlider::groove:horizontal{height:6px;border-radius:3px;background:rgba(255,255,255,25)}
QSlider::sub-page:horizontal{border-radius:3px;background:COR}
QSlider::handle:horizontal{width:17px;margin:-6px 0;border-radius:8px;background:#FFF0C2;border:2px solid COR}
QToolTip{background:#2D2057;color:#FFF0C2;border:1px solid COR;padding:6px;border-radius:7px}
QLabel#title{font:800 25pt 'Segoe UI';color:#FFF4D6;padding:5px 0}
QCheckBox{background:rgba(255,255,255,9);border:1px solid rgba(255,255,255,16);border-radius:14px;padding:15px;spacing:13px}
QCheckBox:hover{border-color:rgba(255,176,0,130)}
QCheckBox::indicator{width:19px;height:19px;border-radius:6px;border:2px solid #88799F;background:rgba(0,0,0,35)}
QCheckBox::indicator:checked{background:COR;border-color:COR}
QSpinBox{background:rgba(255,255,255,12);border:1px solid rgba(255,255,255,25);border-radius:12px;padding:8px}
QComboBox::drop-down{border:0;width:25px}
QSlider{padding:6px 2px}
"""

def arredondar(pm, r=16):
    fim = QPixmap(pm.size()); fim.fill(Qt.transparent)
    p = QPainter(fim); p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath(); path.addRoundedRect(QRectF(fim.rect()), r, r)
    p.setClipPath(path); p.drawPixmap(0, 0, pm); p.end()
    return fim

def botao(texto, fn, principal=False):
    b = QPushButton(texto); b.clicked.connect(lambda *_: fn())
    if principal: b.setObjectName("main")
    return b

def titulo(texto):
    l = QLabel(texto); l.setObjectName("title"); return l


class DesktopHUD(QWidget):
    """Widgets de ambiente no desktop, inspirados nas referências enviadas."""
    def __init__(self, app):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.app = app
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.timer = QTimer(self); self.timer.timeout.connect(self.update); self.timer.start(1000)
        self.show()
        self.dock = QFrame(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.dock.setObjectName('desktopDock')
        self.dock.setStyleSheet("QFrame#desktopDock{background:rgba(36,25,70,235);border:1px solid rgba(255,255,255,45);border-radius:22px} QPushButton{background:rgba(255,255,255,12);border:1px solid rgba(255,255,255,18);border-radius:13px;font:20pt 'Segoe UI Emoji';padding:5px} QPushButton:hover{background:rgba(255,176,0,65);border-color:#FFB800}")
        row=QHBoxLayout(self.dock); row.setContentsMargins(10,8,10,8); row.setSpacing(7)
        for glyph, tip, fn in [('📁','Explorador de ficheiros',self.explorer),('⚙','Definições',app.abrir_personalizacao),('🖼','Zulito Store',app.showNormal),('🌐','Navegador',self.browser),('🎵','Spotify',self.spotify),('🗑','Reciclagem',self.recycle),('📝','Editar nota',self.edit_note)]:
            b=QPushButton(glyph); b.setFixedSize(48,48); b.setToolTip(tip); b.clicked.connect(fn); row.addWidget(b)
        self.dock.adjustSize(); self.position_dock(); self.dock.show()

    def position_dock(self):
        g=QApplication.primaryScreen().availableGeometry()
        self.dock.move(g.x()+(g.width()-self.dock.width())//2, g.y()+g.height()-self.dock.height()-12)

    def explorer(self):
        import subprocess
        subprocess.Popen(['explorer.exe'])
    def browser(self): QDesktopServices.openUrl(QUrl('https://www.google.com'))
    def spotify(self): QDesktopServices.openUrl(QUrl('https://open.spotify.com'))
    def recycle(self): QDesktopServices.openUrl(QUrl('shell:RecycleBinFolder'))
    def edit_note(self):
        value, ok = QInputDialog.getMultiLineText(self.app, 'Nota rápida', 'Texto apresentado no widget:', str(self.app.cfg.get('desktop_note','')))
        if ok:
            self.app.save(desktop_note=value[:300])
            self.update()

    def paintEvent(self, _):
        if not self.app.cfg.get('desktop_widgets', True): return
        p=QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        W,H=self.width(),self.height(); now=time.localtime(); accent=QColor(self.app.cfg.get('cor','#FFB800'))
        def panel(x,y,w,h):
            p.setPen(QPen(QColor(255,255,255,38),1)); p.setBrush(QColor(24,23,29,176)); p.drawRoundedRect(QRectF(x,y,w,h),16,16)
        # Cabeçalho central
        p.setPen(QColor('#F4F2F5')); p.setFont(QFont('Segoe UI', max(24,H//25), QFont.Light)); p.drawText(QRectF(W*.25,22,W*.5,75),Qt.AlignCenter,time.strftime('%A').upper())
        p.setFont(QFont('Segoe UI',10,QFont.DemiBold)); p.drawText(QRectF(W*.35,94,W*.3,24),Qt.AlignCenter,time.strftime('%d DE %B, %Y').upper())
        p.setPen(accent); p.drawText(QRectF(W*.4,119,W*.2,22),Qt.AlignCenter,'— '+time.strftime('%H:%M')+' —')
        # Relógio lateral esquerdo
        p.setPen(QColor('#F7F5F7')); p.setFont(QFont('Segoe UI', max(46,H//12), QFont.Light)); p.drawText(QRectF(70,H*.43,380,100),Qt.AlignLeft|Qt.AlignVCenter,time.strftime('%H:%M'))
        p.setFont(QFont('Segoe UI',11)); p.drawText(QRectF(78,H*.43+92,390,28),Qt.AlignLeft,time.strftime('%A, %d de %B %Y'))
        # Nota rápida
        panel(72,H-145,260,94); p.setPen(accent); p.setFont(QFont('Segoe UI',10,QFont.Bold)); p.drawText(88,H-119,'NOTA RÁPIDA')
        p.setPen(QColor('#F4F2F5')); p.setFont(QFont('Segoe UI',10)); note=self.app.cfg.get('desktop_note','Bem-vindo à Zulito Store')
        p.drawText(QRectF(88,H-104,230,42),Qt.TextWordWrap,str(note)[:100])
        # Calendário compacto à direita
        x,y,w,h=W-290,H-300,245,225; panel(x,y,w,h)
        p.setPen(QColor('#F4F2F5')); p.setFont(QFont('Segoe UI',10,QFont.DemiBold)); p.drawText(QRectF(x+15,y+12,w-30,24),Qt.AlignLeft,time.strftime('%B %Y').capitalize())
        p.setFont(QFont('Segoe UI',8)); p.setPen(QColor('#BEB9C4'))
        heads=['S','T','Q','Q','S','S','D']
        for i,v in enumerate(heads): p.drawText(QRectF(x+12+i*31,y+43,29,20),Qt.AlignCenter,v)
        weeks=calendar.monthcalendar(now.tm_year,now.tm_mon)
        for ri,week in enumerate(weeks):
            for ci,day in enumerate(week):
                xx=x+12+ci*31; yy=y+68+ri*27
                if day==now.tm_mday: p.setPen(Qt.NoPen); p.setBrush(accent); p.drawEllipse(QRectF(xx+4,yy,22,22)); p.setPen(QColor('#211638'))
                else: p.setPen(QColor('#F4F2F5'))
                if day: p.drawText(QRectF(xx,yy,29,22),Qt.AlignCenter,str(day))
        # Indicadores do computador
        bx,by=W-505,H-170; panel(bx,by,190,92)
        p.setPen(QColor('#F4F2F5')); p.setFont(QFont('Segoe UI',9,QFont.DemiBold)); p.drawText(QRectF(bx+12,by+10,166,20),Qt.AlignLeft,'SISTEMA')
        try:
            import psutil
            cpu=psutil.cpu_percent(); ram=psutil.virtual_memory().percent
            status=f'CPU  {cpu:.0f}%     RAM  {ram:.0f}%'
        except Exception: status='CPU  —       RAM  —'
        p.setFont(QFont('Segoe UI',10)); p.drawText(QRectF(bx+12,by+40,166,25),Qt.AlignLeft,status)
        p.end()

    def close(self):
        self.timer.stop(); self.dock.close(); super().close()


class App(QWidget):
    def __init__(s):
        super().__init__()
        s.setObjectName("App")
        s.setAttribute(Qt.WA_StyledBackground); s.cache = {}
        s.cfg = load(); s.wall = Wall(s.cfg)
        s.pausa = False; s.manual_pausa = False; s.auto_pausa = False
        s.setWindowTitle("Zulito Store"); s.resize(1180, 700); s.setAcceptDrops(True)
        root = QVBoxLayout(s); root.setContentsMargins(22, 18, 22, 20); root.setSpacing(16)
        topo = QFrame(); topo.setObjectName("card"); root.addWidget(topo)
        nav = QHBoxLayout(topo); nav.setContentsMargins(18, 12, 18, 12); nav.setSpacing(10); marca = QLabel(); marca.setPixmap(QPixmap(LOGO).scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation)); nav.addWidget(marca)
        nome_marca = QLabel("<b>ZULITO</b> <span style='color:#FFB800'>STORE</span>"); nome_marca.setStyleSheet("font-size:15pt;letter-spacing:1px"); nav.addWidget(nome_marca); nav.addStretch()
        s.pages = QStackedWidget(); root.addWidget(s.pages); s.nav = []
        for i, nome in enumerate(("Início", "Explorar", "Os meus", "Personalizar", "Ajustes")):
            b = botao(nome, lambda i=i: s.ir(i)); b.setObjectName("nav"); b.setCheckable(True); nav.addWidget(b); s.nav.append(b)
        nav.addStretch()

        def pagina(nome=None):
            w = QWidget(); v = QVBoxLayout(w); v.setSpacing(14)
            if nome: v.addWidget(titulo(nome))
            if nome in ("Personalizar", "Ajustes"): w.setMaximumWidth(720)
            r = QScrollArea(); r.setWidgetResizable(True); r.setFrameShape(QFrame.NoFrame); r.setWidget(w); r.setAlignment(Qt.AlignHCenter); s.pages.addWidget(r); return v

        v = pagina()
        destaque = QFrame(); destaque.setObjectName("card"); v.addWidget(destaque)
        h = QHBoxLayout(destaque); h.setContentsMargins(34, 24, 24, 24)
        esq = QVBoxLayout(); h.addLayout(esq, 1); esq.addStretch()
        esq.addWidget(titulo("O teu ambiente,\nà tua maneira."))
        linha = QHBoxLayout(); esq.addLayout(linha); esq.addStretch()
        linha.addWidget(botao("Explorar wallpapers", lambda: s.ir(1), True))
        linha.addWidget(botao("Surpreende-me", s.surpresa)); linha.addWidget(botao("Pausar", s.pausar)); linha.addStretch()
        s.hero = QLabel(); s.hero.setFixedSize(420, 236); h.addWidget(s.hero)
        linha = QHBoxLayout(); v.addLayout(linha)
        for texto, i in (("＋  Os meus ficheiros\nImagens, GIF e vídeos", 2), ("◷  Widgets\nRelógio, calendário e nota", 3), ("⚙  Ajustes\nCor e arranque", 4)):
            b = botao(texto, lambda i=i: s.ir(i)); b.setObjectName("atalho"); linha.addWidget(b)
        v.addWidget(QLabel("<h3>Na galeria</h3>")); s.fila = QHBoxLayout(); v.addLayout(s.fila); v.addStretch()

        v = pagina("Explorar")
        h = QHBoxLayout(); v.addLayout(h)
        s.busca = QLineEdit(); s.busca.setPlaceholderText("Procurar por nome"); s.busca.textChanged.connect(s.refresh)
        h.addWidget(s.busca, 1); h.addWidget(botao("Adicionar ficheiros", s.pick)); h.addWidget(botao("Catálogo 4K", s.abrir_catalogo))
        h = QHBoxLayout(); v.addLayout(h, 1)
        s.tipo = QListWidget(); s.tipo.setFixedWidth(150)
        s.tipo.addItems(["Todos", "Animados", "Imagens", "Vídeos", "Favoritos", "Meus", "Grátis", "VIP"]); s.tipo.setCurrentRow(0)
        s.tipo.currentRowChanged.connect(s.refresh); h.addWidget(s.tipo)
        s.list = QListWidget(); s.list.setViewMode(QListWidget.IconMode); s.list.setIconSize(QSize(190, 108))
        s.list.setResizeMode(QListWidget.Adjust); s.list.setMovement(QListWidget.Static); s.list.setSpacing(8)
        s.list.currentItemChanged.connect(s.ver); s.list.itemDoubleClicked.connect(s.apply); h.addWidget(s.list, 1)
        painel = QFrame(); painel.setObjectName("card"); h.addWidget(painel); lado = QVBoxLayout(painel)
        s.previa = QLabel(); s.previa.setFixedSize(260, 148); lado.addWidget(s.previa)
        s.nome = QLabel("Nenhum selecionado"); s.nome.setStyleSheet("font-size:16pt;font-weight:700"); lado.addWidget(s.nome)
        s.info = QLabel(); s.info.setWordWrap(True); s.info.setFixedWidth(260); lado.addWidget(s.info)
        lado.addWidget(botao("Aplicar wallpaper", lambda: s.apply(s.list.currentItem()), True))
        s.b_fav = botao("Guardar nos favoritos", s.favorito); lado.addWidget(s.b_fav)
        s.b_remover = botao("Remover", s.remove); lado.addWidget(s.b_remover)
        s.l_zoom = QLabel(); lado.addWidget(s.l_zoom)
        s.zoom = QSlider(Qt.Horizontal); s.zoom.setRange(100, 200); s.zoom.setValue(s.cfg.get("zoom", 100)); lado.addWidget(s.zoom)
        s.zoom.valueChanged.connect(s.mudar_zoom); s.mudar_zoom(s.zoom.value())
        lado.addWidget(botao("Repor zoom", lambda: s.zoom.setValue(100))); lado.addStretch()
        s.pages.addWidget(QWidget())  # "Os meus" usa a página Explorar

        def opcao(v, texto, valor, fn):
            c = QCheckBox(texto); c.setChecked(valor); c.toggled.connect(fn); v.addWidget(c)

        v = pagina("Personalizar")
        opcao(v, "Relógio e data", s.cfg["clock"], lambda on: s.save(clock=on))
        opcao(v, "Calendário", s.cfg["cal"], lambda on: s.save(cal=on))
        s.extras = Extras(s, v); v.addStretch()

        v = pagina("Ajustes")
        opcao(v, "Abrir com o Windows", s.startup(), s.startup)
        opcao(v, "Trocar de wallpaper automaticamente", s.cfg["rotate"], lambda on: s.save(rotate=on))
        h = QHBoxLayout(); v.addLayout(h); h.addWidget(QLabel("Cor principal"))
        for cor in ("#FFB800", "#ff8a3d", "#e9a23b", "#f6c453", "#d97735"):
            b = QPushButton(); b.setFixedSize(34, 34); b.setStyleSheet(f"background:{cor};border-radius:17px")
            b.clicked.connect(lambda *_, c=cor: s.cor(c)); h.addWidget(b)
        h.addStretch()
        opcao(v, "Pausar durante jogos em ecrã inteiro", s.cfg.get("pausar_jogo", True), lambda on: s.save(pausar_jogo=on))
        v.addWidget(QLabel("Intervalo da troca automática (minutos)"))
        m = QSpinBox(); m.setRange(1, 180); m.setValue(s.cfg.get("minutos", 5)); v.addWidget(m)
        m.valueChanged.connect(lambda n: (s.save(minutos=n), s.t_troca.start(n * 60000)))
        v.addWidget(QLabel("Qualidade da imagem"))
        c = QComboBox(); c.addItems(["Fraco", "Bom", "Forte"]); c.setCurrentText(s.cfg.get("qualidade", "Bom")); c.currentTextChanged.connect(s.qualidade); v.addWidget(c)
        v.addWidget(QLabel("FPS das animações (até 60; VIP até 280)"))
        s.cb_fps = QComboBox(); s.listar_fps(); s.cb_fps.currentTextChanged.connect(s.fps); v.addWidget(s.cb_fps)
        v.addWidget(QLabel("Chave VIP"))
        chave = QLineEdit(s.cfg.get("key", "")); v.addWidget(chave); v.addWidget(botao("Ativar VIP", lambda: s.ativar(chave.text()), True))
        v.addStretch()

        s.tray = QSystemTrayIcon(QIcon(LOGO), s)
        m = QMenu(); m.addAction("Abrir", s.showNormal); m.addAction("Próximo wallpaper", s.surpresa)
        m.addAction("Pausar / retomar", s.pausar); m.addSeparator(); m.addAction("Sair", s.quit)
        s.tray.setContextMenu(m); s.tray.activated.connect(lambda r: r == QSystemTrayIcon.Trigger and s.showNormal()); s.tray.show()
        QShortcut(QKeySequence("Ctrl+O"), s, activated=s.pick)
        QShortcut(QKeySequence("Ctrl+F"), s, activated=lambda: (s.ir(1), s.busca.setFocus()))
        QShortcut(QKeySequence("Ctrl+Space"), s, activated=s.pausar)
        QShortcut(QKeySequence("Ctrl+Right"), s, activated=s.surpresa)
        QShortcut(QKeySequence("Ctrl+L"), s, activated=s.abrir_biblioteca)
        s.refresh(); s.ir(0); s.cor(s.cfg["cor"])
        s.wall.attach(); s.wall.set_wall(s.cfg["wall"]); s.hud = None
        t = QTimer(s); t.timeout.connect(lambda: s.cfg["rotate"] and s.surpresa()); t.start(s.cfg.get("minutos", 5) * 60000); s.t_troca = t
        t = QTimer(s); t.timeout.connect(s.ver_jogo); t.start(1500)
        t = QTimer(s); t.timeout.connect(s.atualizar); t.start(500)

    def toggle_hud(s, on):
        # Mantido por compatibilidade com configurações antigas.
        s.save(desktop_widgets=on)

    def atualizar(s):
        if s.isVisible() and s.pages.currentIndex() == 0:
            s.hero.setPixmap(arredondar(s.wall.grab().scaled(420, 236, Qt.KeepAspectRatio, Qt.SmoothTransformation), 26))

    def ir(s, i):
        for n, b in enumerate(s.nav): b.setChecked(n == i)
        if i in (1, 2): s.tipo.setCurrentRow(5 if i == 2 else 0)
        s.pages.setCurrentIndex(1 if i == 2 else i)

    def montar_fila(s):
        while s.fila.count():
            x = s.fila.takeAt(0).widget()
            if x: x.deleteLater()
        for w in s.todos()[-5:]:
            b = botao("", lambda w=w: s.usar(w)); b.setObjectName("mini"); b.setIcon(QIcon(s.miniatura(w)))
            b.setIconSize(QSize(190, 108)); b.setToolTip(os.path.basename(w)); s.fila.addWidget(b)
        s.fila.addStretch()

    def todos(s):
        def ficheiros(pasta):
            try:
                nomes = os.listdir(pasta)
            except OSError:
                return []
            permitidas = IMG + VID + (".gif",)
            return [os.path.join(pasta, nome)
                    for nome in sorted(nomes, key=str.casefold)
                    if nome.lower().endswith(permitidas)
                    and os.path.isfile(os.path.join(pasta, nome))]
        return list(BUILTIN) + ficheiros(LIB) + ficheiros(PACK)
    def bloqueado(s, w): return os.path.dirname(w) == PACK and "_vip." in w and not e_vip(s.cfg)
    def surpresa(s):
        escolhas = [w for w in s.todos()
                    if w != s.cfg["wall"] and not s.bloqueado(w)]
        if escolhas:
            s.usar(random.choice(escolhas))

    def usar(s, w):
        if not isinstance(w, str) or (w not in BUILTIN and not os.path.isfile(w)):
            QMessageBox.warning(s, "Wallpaper indisponível", "O ficheiro já não existe.")
            s.refresh()
            return
        if s.bloqueado(w):
            QMessageBox.information(s, "VIP", "Este wallpaper é VIP. O VIP custa 5 € (pagamento único). Coloca a tua chave em Ajustes.")
            return
        s.manual_pausa = False
        s.save(wall=w)
        s.wall.set_wall(w)
        s._sync_pause()

    def qualidade(s, q):
        estava_pausado = s.pausa
        s.save(qualidade=q)
        s.wall.set_wall(s.cfg["wall"])
        if estava_pausado:
            s.wall.player.pause()
            if s.wall.movie:
                s.wall.movie.setPaused(True)

    def fps(s, v):
        try:
            s.save(fps=int(v))
        except (TypeError, ValueError):
            return
        if not s.pausa:
            s.wall.timer.start(intervalo(s.cfg))
    def ativar(s, key):
        s.save(key=key); ok = e_vip(s.cfg); s.listar_fps(); s.refresh()
        QMessageBox.information(s, "VIP", "VIP ativado." if ok else "Chave inválida.")
    def listar_fps(s):
        s.cb_fps.blockSignals(True); s.cb_fps.clear(); s.cb_fps.addItems(FPS if e_vip(s.cfg) else FPS[:2])
        try:
            valor = int(s.cfg.get("fps", 60))
        except (TypeError, ValueError):
            valor = 60
        s.cb_fps.setCurrentText(str(min(max(1, valor), 280 if e_vip(s.cfg) else 60)))
        s.cb_fps.blockSignals(False)
    def cor(s, c): s.save(cor=c); QApplication.instance().setStyleSheet(STYLE.replace("COR", c))

    def _sync_pause(s):
        paused = bool(s.manual_pausa or s.auto_pausa)
        if paused == s.pausa:
            return
        s.pausa = paused
        if paused:
            s.wall.timer.stop()
            s.wall.player.pause()
            if s.wall.movie:
                s.wall.movie.setPaused(True)
        else:
            s.wall.timer.start(intervalo(s.cfg))
            if s.wall.player.source().isValid():
                s.wall.player.play()
            if s.wall.movie:
                s.wall.movie.setPaused(False)

    def ver_jogo(s):
        h = u.GetForegroundWindow()
        if not h:
            return
        classe = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, classe, 64)
        rect = wintypes.RECT()
        if not u.GetWindowRect(h, ctypes.byref(rect)):
            return
        metric = u.GetSystemMetrics
        fullscreen = (s.cfg.get("pausar_jogo", True)
                     and classe.value not in ("Progman", "WorkerW", "Shell_TrayWnd")
                     and rect.left <= 0 and rect.top <= 0
                     and rect.right >= metric(0) and rect.bottom >= metric(1))
        s.auto_pausa = bool(fullscreen)
        s._sync_pause()

    def pausar(s):
        s.manual_pausa = not s.manual_pausa
        s._sync_pause()

    def miniatura(s, w):
        if w not in s.cache:
            if w in BUILTIN:
                pm = QPixmap(780, 444)
                pm.fill(QColor(BUILTIN[w]))
                painter = QPainter(pm)
                painter.setRenderHint(QPainter.Antialiasing)
                painter.setPen(QColor(255, 255, 255, 210))
                painter.setFont(QFont("Segoe UI", 30, QFont.DemiBold))
                painter.drawText(pm.rect(), Qt.AlignCenter, w)
                painter.end()
            else:
                pm = QPixmap(w) if w.lower().endswith(IMG + (".gif",)) else QPixmap()
                if w.lower().endswith(VID): s.miniatura_video(w)
            if pm.isNull():
                pm = QPixmap(260, 148); pm.fill(QColor("#2d2250"))
            pm = pm.scaled(260, 148, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation).copy(0, 0, 260, 148)
            s.cache[w] = arredondar(pm)
        return s.cache[w]

    def selo(s, w):
        pm = QPixmap(s.miniatura(w)); vip = "_vip." in w
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen)
        p.setBrush(QColor("#f5b83d" if vip else "#3de8a0")); p.drawRoundedRect(8, 8, 58, 22, 11, 11)
        p.setPen(QColor("#17141d")); p.setFont(QFont("Segoe UI", 9, QFont.Bold)); p.drawText(QRectF(8, 8, 58, 22), Qt.AlignCenter, "VIP" if vip else "Grátis"); p.end()
        return pm

    def miniatura_video(s, w):
        # primeiro fotograma do vídeo; chega um pouco depois e substitui o retângulo liso
        player, sink = QMediaPlayer(s), QVideoSink(s); player.setVideoSink(sink)
        def chegou(f):
            img = f.toImage()
            if img.isNull() or player.property("feito"): return
            player.setProperty("feito", True)
            pm = QPixmap.fromImage(img).scaled(260, 148, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation).copy(0, 0, 260, 148)
            s.cache[w] = arredondar(pm)
            for i in range(s.list.count()):
                if s.list.item(i).data(Qt.UserRole) == w: s.list.item(i).setIcon(QIcon(s.selo(w)))
            QTimer.singleShot(0, lambda: (player.stop(), player.deleteLater(), sink.deleteLater()))
        sink.videoFrameChanged.connect(chegou); player.setSource(QUrl.fromLocalFile(w)); player.play()

    def refresh(s, *_):
        antes = s.list.currentItem().data(Qt.UserRole) if s.list.currentItem() else None
        s.list.clear(); s.montar_fila(); f = s.tipo.currentItem().text()
        for w in s.todos():
            low, nome = w.lower(), os.path.basename(w)
            ok = {"Todos": True, "Animados": w in BUILTIN or low.endswith(".gif"), "Imagens": low.endswith(IMG),
                  "Vídeos": low.endswith(VID), "Favoritos": w in s.cfg["fav"], "Meus": os.path.dirname(w) == LIB, "VIP": "_vip." in w, "Grátis": "_vip." not in w}[f]
            if ok and s.busca.text().lower() in nome.lower():
                it = QListWidgetItem(QIcon(s.selo(w)), ("★ " if w in s.cfg["fav"] else "") + nome.split("_vip")[0].split(".")[0].replace("_", " ")[:24])
                it.setData(Qt.UserRole, w); s.list.addItem(it)
                if w == antes: s.list.setCurrentItem(it)
        if not s.list.currentItem() and s.list.count(): s.list.setCurrentRow(0)
        if not s.list.count(): s.previa.clear(); s.info.clear(); s.nome.setText("Nada por aqui"); s.b_remover.hide()

    def mudar_zoom(s, v):
        s.save(zoom=v); s.l_zoom.setText(f"Zoom no ecrã: {v}%"); s.wall.update()

    def ver(s, it, *_):
        if not it: return
        w = it.data(Qt.UserRole); s.previa.setPixmap(s.miniatura(w))
        s.nome.setText(os.path.splitext(os.path.basename(w))[0].replace("_vip", "").replace("_", " "))
        linhas = []
        if w in BUILTIN: linhas.append("Tipo: animado, desenhado pela app")
        else:
            low = w.lower()
            linhas.append("Tipo: " + ("vídeo" if low.endswith(VID) else "GIF" if low.endswith(".gif") else "imagem"))
            tam = QImageReader(w).size()
            if tam.isValid(): linhas.append(f"Resolução: {tam.width()} × {tam.height()}")
            linhas.append(f"Tamanho: {os.path.getsize(w) / 1048576:.1f} MB")
        linhas.append("Acesso: " + (("VIP (bloqueado)" if s.bloqueado(w) else "VIP") if "_vip." in w else "grátis"))
        if w == s.cfg["wall"]: linhas.append("Está em uso agora")
        s.info.setText("\n".join(linhas))
        s.b_fav.setText("Tirar dos favoritos" if w in s.cfg["fav"] else "Guardar nos favoritos")
        s.b_remover.setVisible(os.path.dirname(w) == LIB)

    def favorito(s):
        it = s.list.currentItem()
        if it:
            w = it.data(Qt.UserRole); fav = s.cfg["fav"]
            s.save(fav=[x for x in fav if x != w] if w in fav else fav + [w]); s.refresh()

    def apply(s, it):
        if it: s.usar(it.data(Qt.UserRole))

    def save(s, **kw):
        s.cfg.update(kw)
        os.makedirs(DATA, exist_ok=True)
        fd, temporario = tempfile.mkstemp(prefix="config-", suffix=".tmp", dir=DATA)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as ficheiro:
                json.dump(s.cfg, ficheiro, ensure_ascii=False, indent=2)
                ficheiro.flush()
                os.fsync(ficheiro.fileno())
            os.replace(temporario, CFG)
        except Exception:
            try:
                os.unlink(temporario)
            except OSError:
                pass
            raise

    def startup(s, on=None):
        run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        if on is None:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_READ) as key:
                    winreg.QueryValueEx(key, "ZulitoStore")
                return True
            except OSError:
                return False
        try:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
                if on:
                    cmd = (f'"{sys.executable}"' if getattr(sys, "frozen", False)
                           else f'"{sys.executable}" "{os.path.join(os.path.dirname(os.path.abspath(__file__)), "arrancar.py")}"')
                    winreg.SetValueEx(key, "ZulitoStore", 0, winreg.REG_SZ, cmd + " --oculto")
                else:
                    try:
                        winreg.DeleteValue(key, "ZulitoStore")
                    except FileNotFoundError:
                        pass
        except OSError as exc:
            QMessageBox.warning(s, "Arranque do Windows", f"Não foi possível alterar esta opção:\\n{exc}")

    def add(s, files):
        falhas = []
        os.makedirs(LIB, exist_ok=True)
        for f in files:
            if not f or not os.path.isfile(f) or not f.lower().endswith(IMG + VID + (".gif",)):
                continue
            base, ext = os.path.splitext(os.path.basename(f))
            destino, numero = os.path.join(LIB, base + ext), 2
            while os.path.exists(destino):
                destino = os.path.join(LIB, f"{base} ({numero}){ext}")
                numero += 1
            try:
                shutil.copy2(f, destino)
            except OSError as exc:
                falhas.append(f"{os.path.basename(f)}: {exc}")
        s.refresh()
        if falhas:
            QMessageBox.warning(s, "Ficheiros não adicionados", "\\n".join(falhas[:8]))

    def pick(s): s.add(QFileDialog.getOpenFileNames(s, "Escolher wallpapers", "", "Imagens e vídeos (*.png *.jpg *.jpeg *.bmp *.webp *.gif *.mp4 *.webm *.mov *.mkv *.avi)")[0])
    def dragEnterEvent(s, e): e.acceptProposedAction()
    def dropEvent(s, e): s.add([x.toLocalFile() for x in e.mimeData().urls()])

    def remove(s):
        it = s.list.currentItem()
        if not it or os.path.dirname(it.data(Qt.UserRole)) != LIB: return
        path = it.data(Qt.UserRole)
        if path == s.cfg["wall"]: s.save(wall="Neve"); s.wall.set_wall("Neve")
        try:
            os.remove(path)
        except OSError as exc:
            QMessageBox.warning(s, "Não foi possível remover", str(exc))
            return
        s.save(fav=[x for x in s.cfg.get("fav", []) if x != path])
        s.cache.pop(path, None)
        s.refresh()

    def abrir_catalogo(s):
        QDesktopServices.openUrl(QUrl("https://4kwallpapers.com/most-popular-4k-wallpapers/"))

    def abrir_biblioteca(s):
        os.makedirs(LIB, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(LIB))

    def abrir_ecra(s): QDesktopServices.openUrl(QUrl("ms-settings:display"))
    def abrir_personalizacao(s): QDesktopServices.openUrl(QUrl("ms-settings:personalization"))
    def abrir_som(s): QDesktopServices.openUrl(QUrl("ms-settings:sound"))
    def abrir_energia(s): QDesktopServices.openUrl(QUrl("ms-settings:powersleep"))

    def abrir_arranque(s):
        try:
            import subprocess
            subprocess.Popen(["explorer.exe", "shell:startup"])
        except OSError as exc:
            QMessageBox.warning(s, "Pasta de arranque", str(exc))

    def atualizar_monitor(s):
        screen = QApplication.primaryScreen()
        if not screen:
            s.monitor_info.setText("Não foi possível detetar o monitor principal.")
            return
        size = screen.size(); geo = screen.geometry()
        hz = screen.refreshRate()
        s.monitor_info.setText(
            f"Resolução: {size.width()} × {size.height()} px\n"
            f"Taxa de atualização: {hz:.0f} Hz\n"
            f"Escala do sistema: {screen.devicePixelRatio():.2f}×\n"
            f"Área do ecrã: {geo.width()} × {geo.height()} px"
        )

    def closeEvent(s, e): e.ignore(); s.hide()

    def quit(s):
        s.t_troca.stop()
        s.extras.fechar()
        s.wall.timer.stop()
        if getattr(s, "hud", None): s.hud.close()
        s.wall.player.stop()
        s.wall.close()
        QApplication.quit()

class ProtecaoCaptura(QObject):
    """Pede ao Windows para excluir as janelas da app de capturas compatíveis."""
    WDA_EXCLUDEFROMCAPTURE = 0x00000011

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Show, QEvent.WinIdChange) and isinstance(obj, QWidget):
            if obj.isWindow():
                QTimer.singleShot(0, lambda janela=obj: self.proteger(janela))
        return False

    def proteger(self, janela):
        try:
            hwnd = int(janela.winId())
            ctypes.windll.user32.SetWindowDisplayAffinity(
                wintypes.HWND(hwnd), self.WDA_EXCLUDEFROMCAPTURE
            )
        except (AttributeError, OSError, RuntimeError, TypeError, ValueError):
            pass

if __name__ == "__main__":
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ZulitoStore")  # ícone próprio na barra de tarefas
    a = QApplication(sys.argv); a.setQuitOnLastWindowClosed(False); a.setWindowIcon(QIcon(LOGO))
    protecao = ProtecaoCaptura(a)
    a.installEventFilter(protecao)
    w = App()
    if "--oculto" not in sys.argv: w.show()
    sys.exit(a.exec())
