import os, struct, zlib, operator
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageDraw, ImageTk

def kolor_tibia(b):
    if b == 0: return (0, 0, 0)
    if b < 216: return ((b // 36) * 51, ((b % 36) // 6) * 51, (b % 6) * 51)
    return (255, 0, 255)

def kolor_path(b):
    if b == 0: return (20, 20, 20)
    if b == 255: return (220, 0, 0)
    if b <= 80: return (0, 255, 100)
    if b <= 120: return (50, 180, 50)
    if b <= 160: return (240, 220, 0)
    if b <= 210: return (255, 130, 0)
    return (160, 40, 140)

def parsuj_ogon(ogon):
    markery, raport = [], []
    if len(ogon) < 4: return markery, "Brak markerow (0x20000+)."
    liczba, = struct.unpack_from("<I", ogon, 0)
    raport.append(f"Markery: {liczba}")
    if liczba <= 500:
        off = 4
        for nr in range(1, liczba + 1):
            if off + 14 > len(ogon): break
            gx, gy, ik, dl = struct.unpack_from("<IIIH", ogon, off)
            off += 14
            if off + dl > len(ogon): break
            opis = ogon[off:off+dl].decode("cp1250", errors="replace").strip("\x00")
            off += dl
            markery.append((nr, gx & 0xFF, gy & 0xFF))
            raport.append(f"#{nr} ({gx},{gy}): {opis}")
    return markery, "\n".join(raport)

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Edytor .map (Malowanie + Zapis)")
        self.folder, self.wszystkie, self.widoczne = ".", [], []
        self.dane, self.ogon, self.markery, self.sciezka_akt = None, b"", [], None
        self.var_bajt, self.var_rozmiar = tk.StringVar(value="255"), tk.IntVar(value=1)

        p1 = tk.Frame(root); p1.pack(fill=tk.X, padx=8, pady=4)
        tk.Button(p1, text="Folder...", command=self.wybierz).pack(side=tk.LEFT)
        tk.Button(p1, text="Zapisz .map", command=self.zapisz, bg="#28a745", fg="white", font=("Arial", 9, "bold")).pack(side=tk.LEFT, padx=8)
        tk.Label(p1, text="Pedzel (0-255):").pack(side=tk.LEFT)
        tk.Entry(p1, textvariable=self.var_bajt, width=5).pack(side=tk.LEFT, padx=3)
        tk.Label(p1, text="Grubosc:").pack(side=tk.LEFT, padx=(6, 2))
        tk.OptionMenu(p1, self.var_rozmiar, 1, 2, 4, 8).pack(side=tk.LEFT)

        p2 = tk.Frame(root); p2.pack(fill=tk.X, padx=8, pady=2)
        for txt, val in [("Czarny(0)", "0"), ("Trawa(24)", "24"), ("Woda(40)", "40"), ("Bruk(129)", "129"), ("TrawaPath(100)", "100"), ("Sciana(186)", "186")]:
            tk.Button(p2, text=txt, command=lambda v=val: self.var_bajt.set(v), font=("Arial", 8)).pack(side=tk.LEFT, padx=2)

        gl = tk.Frame(root); gl.pack(fill=tk.BOTH, expand=True, padx=8, pady=5)
        self.lb = tk.Listbox(gl, width=20, exportselection=False); self.lb.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        self.lb.bind("<<ListboxSelect>>", self.klik)

        sr = tk.Frame(gl); sr.pack(side=tk.LEFT)
        self.lbl_ku = tk.Label(sr, text="LPM: Maluj | PPM: Pobierz bajt", font=("Consolas", 9, "bold"), bg="#222", fg="#0f8", pady=4); self.lbl_ku.pack(fill=tk.X, pady=4)
        ob = tk.Frame(sr); ob.pack()
        self.pk = tk.Label(ob, cursor="crosshair"); self.pk.pack(side=tk.LEFT, padx=4)
        self.pr = tk.Label(ob, cursor="crosshair"); self.pr.pack(side=tk.LEFT, padx=4)

        self.pk.bind("<Motion>", lambda e: self.ruch(e, 0))
        self.pr.bind("<Motion>", lambda e: self.ruch(e, 0x10000))
        self.pk.bind("<B1-Motion>", lambda e: self.maluj(e, 0))
        self.pk.bind("<Button-1>", lambda e: self.maluj(e, 0))
        self.pr.bind("<B1-Motion>", lambda e: self.maluj(e, 0x10000))
        self.pr.bind("<Button-1>", lambda e: self.maluj(e, 0x10000))
        self.pk.bind("<Button-3>", lambda e: self.pipeta(e, 0))
        self.pr.bind("<Button-3>", lambda e: self.pipeta(e, 0x10000))

        self.txt_r = tk.Text(gl, width=26, font=("Consolas", 9)); self.txt_r.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))
        self.indeksuj()

    def ruch(self, e, baza):
        if not self.dane: return
        x, y = e.x // 2, e.y // 2
        if 0 <= x < 256 and 0 <= y < 256:
            ok = x * 256 + y
            bk, br = operator.getitem(self.dane, ok), operator.getitem(self.dane, 0x10000 + ok)
            self.lbl_ku.config(text=f"X:{x:3d} Y:{y:3d} | Kolor: {bk} (0x{bk:02X}) | Path: {br} (0x{br:02X})")

    def pipeta(self, e, baza):
        if not self.dane: return
        x, y = e.x // 2, e.y // 2
        if 0 <= x < 256 and 0 <= y < 256:
            val = operator.getitem(self.dane, baza + x * 256 + y)
            self.var_bajt.set(str(val))

    def maluj(self, e, baza):
        if not self.dane: return
        try: val = max(0, min(255, int(self.var_bajt.get(), 0)))
        except ValueError: return
        cx, cy, r = e.x // 2, e.y // 2, self.var_rozmiar.get()
        for dx in range(r):
            for dy in range(r):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < 256 and 0 <= ny < 256:
                    operator.setitem(self.dane, baza + nx * 256 + ny, val)
        self.odswiez_obrazy()

    def odswiez_obrazy(self):
        img_k, img_r = Image.new("RGB", (256, 256)), Image.new("RGB", (256, 256))
        pk, pr = img_k.load(), img_r.load()
        idx = 0
        for x in range(256):
            for y in range(256):
                pk[x, y] = kolor_tibia(operator.getitem(self.dane, idx))
                pr[x, y] = kolor_path(operator.getitem(self.dane, 0x10000 + idx))
                idx += 1
        img_k = img_k.resize((512, 512), Image.Resampling.NEAREST)
        img_r = img_r.resize((512, 512), Image.Resampling.NEAREST)
        if self.markery:
            draw = ImageDraw.Draw(img_k)
            for nr, lx, ly in self.markery:
                px, py = lx * 2 + 1, ly * 2 + 1
                draw.rectangle((px-5, py-5, px+5, py+5), outline=(0, 255, 255), width=2)
        self.tk_k, self.tk_r = ImageTk.PhotoImage(img_k), ImageTk.PhotoImage(img_r)
        self.pk.config(image=self.tk_k); self.pr.config(image=self.tk_r)

    def wybierz(self):
        f = filedialog.askdirectory(initialdir=self.folder)
        if f: self.folder = f; self.indeksuj()

    def indeksuj(self):
        w = [(n.lower(), n, os.path.join(self.folder, n)) for n in os.listdir(self.folder) if n.lower().endswith(".map")]
        w.sort(key=operator.itemgetter(0))
        self.widoczne = [(n, sc) for _, n, sc in w]
        self.lb.delete(0, tk.END)
        for n, _ in self.widoczne: self.lb.insert(tk.END, n)
        if self.widoczne: self.lb.selection_set(0); self.zaladuj(0)

    def klik(self, e):
        sel = self.lb.curselection()
        if sel: idx, = sel; self.zaladuj(idx)

    def zaladuj(self, idx):
        n, sc = operator.getitem(self.widoczne, idx)
        self.sciezka_akt = sc
        with open(sc, "rb") as f: surowe = f.read()
        try: surowe = zlib.decompress(surowe)
        except zlib.error: pass
        self.ogon = surowe[0x20000:] if len(surowe) > 0x20000 else b""
        if len(surowe) < 0x20000: surowe = surowe.ljust(0x20000, b"\x00")
        self.dane = bytearray(surowe[:0x20000])
        self.markery, rap = parsuj_ogon(self.ogon)
        self.txt_r.delete("1.0", tk.END); self.txt_r.insert(tk.END, rap)
        self.odswiez_obrazy()

    def zapisz(self):
        if not self.sciezka_akt or not self.dane: return
        with open(self.sciezka_akt, "wb") as f:
            f.write(bytes(self.dane) + self.ogon)
        messagebox.showinfo("Zapisano", f"Plik zapisany:\n{os.path.basename(self.sciezka_akt)}")

if __name__ == "__main__":
    root = tk.Tk(); App(root); root.mainloop()
