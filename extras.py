"""Widgets flutuantes."""
import os, time, calendar, ctypes
from ctypes import wintypes
from PySide6.QtCore import QRect, Qt, QTimer, QRectF, QFileInfo, QSize
from PySide6.QtGui import *
from PySide6.QtWidgets import *

class Vidro(QWidget):
    """Janela sem moldura, com cartão translúcido, que se arrasta com o rato."""
    def __init__(s, app, nome, w, h, pos, topo=False):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | (Qt.WindowStaysOnTopHint if topo else Qt.WindowStaysOnBottomHint))
        s.app, s.chave, s.ini = app, "pos_" + nome, None
        s.setAttribute(Qt.WA_TranslucentBackground)
        s.resize(w, h)
        try:
            xy = app.cfg.get(s.chave, pos)
            if not isinstance(xy, (list, tuple)) or len(xy) != 2:
                xy = pos
            s.move(int(xy[0]), int(xy[1]))
        except (TypeError, ValueError, OverflowError):
            s.move(*pos)
        t = QTimer(s); t.timeout.connect(s.update); t.start(1000)
    def paintEvent(s, _):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing)
        forma = QPainterPath(); forma.addRoundedRect(QRectF(s.rect()).adjusted(1, 1, -1, -1), 24, 24)
        # acrílico: o bocado do wallpaper por trás, desfocado
        fundo = s.app.wall.grab(QRect(s.pos(), s.size())).toImage()
        if not fundo.isNull():
            fundo = fundo.scaled(max(1, s.width()//14), max(1, s.height()//14), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            p.save(); p.setClipPath(forma); p.setRenderHint(QPainter.SmoothPixmapTransform); p.drawImage(s.rect(), fundo); p.restore()
        branco = s.app.cfg.get("cartao") == "Branco"
        try:
            forca = max(0, min(100, int(s.app.cfg.get("forca", 60))))
        except (TypeError, ValueError):
            forca = 60
        p.setBrush(QColor(255, 255, 255, forca*255//100) if branco else QColor(28, 24, 44, forca*255//100))
        p.setPen(QColor(255, 255, 255, 60)); p.drawPath(forma)
        p.setPen(s.tinta()); s.desenhar(p)
    def desenhar(s, p): pass
    def tinta(s): return QColor("#17141d" if s.app.cfg.get("cartao") == "Branco" else "white")
    def texto(s, p, r, t, tam, peso=QFont.Normal, al=Qt.AlignCenter):
        p.setFont(QFont("Segoe UI", tam, peso)); p.drawText(QRectF(*r), al, t)
    def mousePressEvent(s, e): s.ini = e.globalPosition().toPoint() - s.pos()
    def mouseMoveEvent(s, e):
        if s.ini is not None: s.move(e.globalPosition().toPoint() - s.ini)
    def mouseReleaseEvent(s, e): s.ini = None; s.app.save(**{s.chave: [s.x(), s.y()]})

class Relogio(Vidro):
    def desenhar(s, p):
        s.texto(p, (0, 10, 280, 80), time.strftime("%H:%M"), 46, QFont.Light)
        s.texto(p, (0, 92, 280, 30), time.strftime("%d/%m/%Y"), 12)

class Calendario(Vidro):
    def desenhar(s, p):
        d = time.localtime()
        for r, sem in enumerate([list("STQQSSD")] + calendar.monthcalendar(d.tm_year, d.tm_mon)):
            for i, n in enumerate(sem):
                caixa = (18 + i*35, 16 + r*30, 35, 28)
                if r and n == d.tm_mday:
                    p.setPen(Qt.NoPen); p.setBrush(QColor(s.app.cfg["cor"])); p.drawEllipse(QRectF(caixa[0]+4, caixa[1]+1, 27, 27))
                    p.setPen(s.tinta())
                if n: s.texto(p, caixa, str(n), 10)

class MEM(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("load", wintypes.DWORD)] + [(f"x{i}", ctypes.c_ulonglong) for i in range(7)]

class Sistema(Vidro):
    antes = (0, 0)
    def desenhar(s, p):
        k = ctypes.windll.kernel32
        t = [wintypes.FILETIME() for _ in range(3)]; k.GetSystemTimes(*map(ctypes.byref, t))
        idle, ker, usr = [(f.dwHighDateTime << 32) + f.dwLowDateTime for f in t]
        di, dt = idle - s.antes[0], ker + usr - s.antes[1]; s.antes = (idle, ker + usr)
        m = MEM(); m.dwLength = ctypes.sizeof(m); k.GlobalMemoryStatusEx(ctypes.byref(m))
        for i, (nome, v) in enumerate((("Processador", max(0, min(100, 100 - 100*di//max(dt, 1)))), ("Memória", m.load))):
            y = 18 + i*48
            s.texto(p, (22, y, 236, 20), f"{nome}  {v}%", 11, al=Qt.AlignLeft)
            for larg, cor in ((236, QColor(255, 255, 255, 35)), (236*v/100, QColor(s.app.cfg["cor"]))):
                p.setPen(Qt.NoPen); p.setBrush(cor); p.drawRoundedRect(QRectF(22, y+26, larg, 8), 4, 4)
            p.setPen(s.tinta())

class Nota(Vidro):
    def __init__(s, *a):
        super().__init__(*a)
        v = QVBoxLayout(s); v.setContentsMargins(18, 30, 18, 18)
        t = QPlainTextEdit(s.app.cfg.get("nota", "")); t.setPlaceholderText("Escreve uma nota")
        t.textChanged.connect(lambda: s.app.save(nota=t.toPlainText())); v.addWidget(t)

class ACCENT(ctypes.Structure):
    _fields_ = [("state", ctypes.c_int), ("flags", ctypes.c_int), ("cor", ctypes.c_uint), ("anim", ctypes.c_int)]
class WCAD(ctypes.Structure):
    _fields_ = [("attr", ctypes.c_int), ("data", ctypes.c_void_p), ("size", ctypes.c_size_t)]

def barra(modo):
    u = ctypes.WinDLL("user32")
    u.FindWindowW.restype = wintypes.HWND
    u.SetWindowCompositionAttribute.argtypes = [wintypes.HWND, ctypes.c_void_p]
    a = ACCENT(*{"Normal": (0, 0, 0, 0), "Transparente": (2, 2, 0, 0), "Vidro": (4, 2, 0x66201018, 0)}[modo])
    d = WCAD(19, ctypes.cast(ctypes.pointer(a), ctypes.c_void_p), ctypes.sizeof(a))
    for nome in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        h = u.FindWindowW(nome, None)
        if h: u.SetWindowCompositionAttribute(h, ctypes.byref(d))

TIPOS = {"relogio": ("Relógio", Relogio, 280, 134, [60, 60]), "calend": ("Calendário", Calendario, 281, 230, [60, 214]),
         "sistema": ("Processador e memória", Sistema, 280, 116, [60, 464]), "nota": ("Nota", Nota, 260, 200, [360, 60])}

class DockGrip(QLabel):
    """Pega visível para mover a dock sem interferir nos botões."""
    def __init__(self, dock):
        super().__init__("⠿", dock)
        self.dock, self.offset = dock, None
        self.setFixedWidth(18)
        self.setAlignment(Qt.AlignCenter)
        self.setCursor(Qt.SizeAllCursor)
        self.setToolTip("Arrasta para mover a barra")
        self.setStyleSheet("color:rgba(255,255,255,190);font-size:16px;background:transparent")
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self.offset = e.globalPosition().toPoint() - self.dock.pos()
    def mouseMoveEvent(self, e):
        if self.offset is not None and e.buttons() & Qt.LeftButton:
            self.dock.move(e.globalPosition().toPoint() - self.offset)
    def mouseReleaseEvent(self, e):
        if self.offset is not None:
            self.offset = None
            self.dock.app.save(pos_dock=[self.dock.x(), self.dock.y()])

class Dock(Vidro):
    """Dock compacta com botões quadrados e ícones nativos do Windows."""
    def __init__(s, app):
        super().__init__(app, "dock", 80, 58, [0, 0], True)
        s.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        s.h = QHBoxLayout(s); s.h.setContentsMargins(8, 6, 8, 6); s.h.setSpacing(5)
        s.setStyleSheet("QPushButton{background:rgba(255,255,255,13);border:1px solid rgba(255,255,255,24);border-radius:10px;padding:3px} QPushButton:hover{background:rgba(255,176,0,65);border:1px solid #FFB800} QLabel{color:white;background:transparent}")
        s.montar()
    def montar(s):
        while s.h.count():
            item=s.h.takeAt(0); w=item.widget()
            if w: w.hide(); w.deleteLater()
        def icone_padrao(nome):
            st=s.style()
            mapa={"Ficheiros":QStyle.SP_DirHomeIcon,"Internet":QStyle.SP_ComputerIcon,"Rede":QStyle.SP_DriveNetIcon,"Lixo":QStyle.SP_TrashIcon,"Adicionar":QStyle.SP_FileDialogNewFolder}
            return st.standardIcon(mapa.get(nome,QStyle.SP_DesktopIcon))
        def b(nome, fn, icone=None, tip=None):
            c=QPushButton(); c.setFixedSize(38,38); c.setIcon(icone or icone_padrao(nome)); c.setIconSize(QSize(23,23)); c.setToolTip(tip or nome); c.clicked.connect(lambda *_: fn()); s.h.addWidget(c); return c
        grip=DockGrip(s); grip.setFixedWidth(12); s.h.addWidget(grip)
        abrir=lambda alvo: (lambda: os.startfile(alvo))
        b("Ficheiros",abrir("explorer.exe"))
        b("Internet",abrir("https://www.google.com"))
        for f in s.app.cfg.get("dock_apps", []):
            ic=QFileIconProvider().icon(QFileInfo(f))
            c=b(os.path.basename(f),abrir(f),ic,os.path.basename(f)+" — botão direito para remover")
            c.setContextMenuPolicy(Qt.CustomContextMenu)
            c.customContextMenuRequested.connect(lambda _, f=f: s.apps([x for x in s.app.cfg["dock_apps"] if x != f]))
        b("Adicionar",s.juntar,tip="Adicionar aplicação")
        b("Rede",abrir("ms-settings:network-wifi"))
        b("Lixo",abrir("shell:RecycleBinFolder"))
        # Área de sistema no canto direito: ações rápidas do Windows.
        sep=QFrame(); sep.setFrameShape(QFrame.VLine); sep.setStyleSheet("color:rgba(255,255,255,55)"); sep.setFixedHeight(27); s.h.addWidget(sep)
        def acao_sistema(nome, fn, sp, dica):
            c=b(nome,fn,s.style().standardIcon(sp),dica); c.setFixedSize(32,32); c.setIconSize(QSize(19,19)); return c
        acao_sistema("Wi-Fi",abrir("ms-settings:network-wifi"),QStyle.SP_DriveNetIcon,"Abrir definições de Wi-Fi e rede")
        acao_sistema("Som",abrir("ms-settings:sound"),QStyle.SP_MediaVolume,"Abrir definições de som e volume")
        acao_sistema("Misturador",abrir("sndvol.exe"),QStyle.SP_MediaVolume,"Abrir misturador de volume")
        acao_sistema("Terminar tarefa",abrir("taskmgr.exe"),QStyle.SP_ComputerIcon,"Gestor de Tarefas — terminar aplicações")
        acao_sistema("Definições rápidas",abrir("ms-settings:quicksettings"),QStyle.SP_FileDialogDetailedView,"Abrir definições rápidas do Windows")
        # Área dinâmica: mostra as janelas abertas, como a barra do Windows.
        s.janelas_layout = QHBoxLayout(); s.janelas_layout.setContentsMargins(5,0,5,0); s.janelas_layout.setSpacing(4)
        s.h.addLayout(s.janelas_layout)
        s.hora=QLabel(time.strftime("%H:%M")); s.hora.setStyleSheet("font: bold 9pt 'Segoe UI';padding:0 5px")
        s.h.addWidget(s.hora); s.centrar()
        if not hasattr(s, "timer_janelas"):
            s.timer_janelas=QTimer(s); s.timer_janelas.timeout.connect(s.atualizar_janelas); s.timer_janelas.start(900)
        s.atualizar_janelas()
    def atualizar_janelas(s):
        if not hasattr(s, "janelas_layout"): return
        user32=ctypes.windll.user32
        encontrados=[]
        atual=os.getpid()
        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def visitar(hwnd, _):
            if not user32.IsWindowVisible(hwnd): return True
            titulo=ctypes.create_unicode_buffer(512); user32.GetWindowTextW(hwnd,titulo,512)
            if not titulo.value.strip(): return True
            pid=ctypes.c_ulong(); user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            ex=user32.GetWindowLongW(hwnd,-20)
            if pid.value==atual or (ex & 0x80) or user32.GetWindow(hwnd,4): return True
            encontrados.append((int(hwnd),titulo.value.strip()))
            return True
        try: user32.EnumWindows(visitar,0)
        except Exception: return
        assinatura=tuple((h,t) for h,t in encontrados)
        if getattr(s,"_assinatura_janelas",None)==assinatura: return
        s._assinatura_janelas=assinatura
        while s.janelas_layout.count():
            item=s.janelas_layout.takeAt(0); w=item.widget()
            if w: w.deleteLater()
        for hwnd,titulo in encontrados[:5]:
            nome=titulo if len(titulo)<=18 else titulo[:17]+"…"
            bot=QPushButton(nome); bot.setFixedHeight(34); bot.setMaximumWidth(145)
            bot.setStyleSheet("QPushButton{color:white;background:rgba(255,255,255,22);border:1px solid rgba(255,176,0,100);border-bottom:3px solid #FFB800;border-radius:8px;padding:3px 9px;font:9pt 'Segoe UI'} QPushButton:hover{background:rgba(255,176,0,75)}")
            bot.setToolTip(titulo+" — clicar para trazer a janela para a frente")
            bot.clicked.connect(lambda _, h=hwnd: s.ativar_janela(h))
            s.janelas_layout.addWidget(bot)
        s.adjustSize()
    def ativar_janela(s, hwnd):
        u=ctypes.windll.user32
        if u.IsIconic(hwnd): u.ShowWindow(hwnd,9)
        else: u.ShowWindow(hwnd,5)
        u.SetForegroundWindow(hwnd)
    def centrar(s):
        s.hora.setText(time.strftime("%H:%M")); s.adjustSize()
        e=QApplication.primaryScreen().availableGeometry(); pos=s.app.cfg.get("pos_dock")
        if isinstance(pos,(list,tuple)) and len(pos)==2:
            try: s.move(int(pos[0]),int(pos[1])); return
            except (TypeError,ValueError,OverflowError): pass
        s.move(e.x()+(e.width()-s.width())//2,e.y()+e.height()-s.height()-8)
    def desenhar(s,p): s.hora.setText(time.strftime("%H:%M"))
    def apps(s,lista): s.app.save(dock_apps=lista); QTimer.singleShot(0,s.montar)
    def juntar(s):
        f,_=QFileDialog.getOpenFileName(None,"Escolher programa","","Programas (*.exe *.lnk)")
        if f: s.apps(s.app.cfg.get("dock_apps",[])+[f])
    def mousePressEvent(s,e):
        if e.button()==Qt.LeftButton: s.ini=e.globalPosition().toPoint()-s.pos()
    def mouseMoveEvent(s,e):
        if s.ini is not None and e.buttons() & Qt.LeftButton: s.move(e.globalPosition().toPoint()-s.ini)
    def mouseReleaseEvent(s,e):
        if s.ini is not None:
            s.ini=None; s.app.save(pos_dock=[s.x(),s.y()])

def mostrar_barra(sim):
    u = ctypes.WinDLL("user32"); u.FindWindowW.restype = wintypes.HWND
    for nome in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        h = u.FindWindowW(nome, None)
        if h: u.ShowWindow(h, 5 if sim else 0)

class Extras:
    def __init__(s, app, v):
        s.app, s.abertos, s.dock = app, {}, None
        v.addWidget(QLabel("WIDGETS INDIVIDUAIS — ativa cada um e arrasta-o livremente"))
        for k, (texto, *_) in TIPOS.items(): s.opcao(v, texto, k)
        v.addWidget(QLabel("BARRA DE TAREFAS — independente dos widgets; ativa e move separadamente"))
        c = QComboBox(); c.addItems(["Transparente", "Vidro", "Normal"])
        c.setCurrentText(app.cfg.get("barra2", "Transparente") if app.cfg.get("barra2") in ("Transparente", "Vidro", "Normal") else "Transparente")
        c.currentTextChanged.connect(lambda m: (app.save(barra2=m), barra(m))); v.addWidget(c)
        # o Windows repõe a barra sozinho, por isso volta-se a aplicar
        modo = lambda: app.cfg.get("barra2", "Transparente")
        t = QTimer(app); t.timeout.connect(lambda: modo() != "Normal" and barra(modo())); t.start(700)
        v.addWidget(QLabel("Cartão dos widgets"))
        c = QComboBox(); c.addItems(["Escuro", "Branco"])
        c.setCurrentText(app.cfg.get("cartao", "Escuro") if app.cfg.get("cartao") in ("Escuro", "Branco") else "Escuro")
        c.currentTextChanged.connect(lambda x: (app.save(cartao=x), s.pintar())); v.addWidget(c)
        v.addWidget(QLabel("Força do fundo"))
        f = QSlider(Qt.Horizontal); f.setRange(10, 95)
        try: f.setValue(max(10, min(95, int(app.cfg.get("forca", 60)))))
        except (TypeError, ValueError): f.setValue(60)
        f.valueChanged.connect(lambda n: (app.save(forca=n), s.pintar())); v.addWidget(f)
        d = QCheckBox("Usar a dock no lugar da barra do Windows"); d.setChecked(app.cfg.get("dock", False)); d.toggled.connect(s.ligar_dock); v.addWidget(d)
        s.ligar_dock(d.isChecked())
    def pintar(s):
        for w in list(s.abertos.values()) + ([s.dock] if s.dock else []):
            if w is s.dock: w.setStyleSheet(f"QPushButton,QLabel{{color:{w.tinta().name()}}}")
            for t in w.findChildren(QPlainTextEdit): t.setStyleSheet(f"color:{w.tinta().name()}")
            w.update()
    def ligar_dock(s, on):
        s.app.save(dock=on)
        if s.dock: s.dock.close(); s.dock = None
        if on: s.dock = Dock(s.app); s.dock.show(); s.pintar()
        mostrar_barra(not on)
    def opcao(s, v, texto, k):
        c = QCheckBox(texto); c.setChecked(s.app.cfg.get("w_" + k, False)); c.toggled.connect(lambda on: s.ligar(k, on)); v.addWidget(c)
        if c.isChecked(): s.ligar(k, True)
    def ligar(s, k, on):
        s.app.save(**{"w_" + k: on})
        if k in s.abertos: s.abertos.pop(k).close()
        if on:
            _, cls, l, a, pos = TIPOS[k]; w = cls(s.app, k, l, a, pos)
            s.abertos[k] = w; w.show(); s.pintar()
    def fechar(s):
        for w in s.abertos.values(): w.close()
        if s.dock: s.dock.close()
        mostrar_barra(True); barra("Normal")
