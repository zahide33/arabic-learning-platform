import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import sqlite3
import os
import threading
from gtts import gTTS
from PIL import Image, ImageTk
import pygame
import time

# Veritabanı ayarları
DB_NAME = "arapca_kelimeler.db"
AUDIO_DIR = "audio_files"
IMG_DIR = "images"

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Arapça Kelime Ezberleme Programı")
        self.root.geometry("900x700")
        
        # Klasörleri oluştur
        if not os.path.exists(AUDIO_DIR):
            os.makedirs(AUDIO_DIR)
        if not os.path.exists(IMG_DIR):
            os.makedirs(IMG_DIR)

        # Pygame mixer başlat
        pygame.mixer.init()
        
        # Değişkenler
        self.current_word_id = None
        self.preview_list = []
        self.current_preview_index = 0
        self.is_playing = False
        
        # Veritabanını hazırla
        self.init_db()
        
        # Sekmeler
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(pady=10, padx=10, fill="both", expand=True)
        
        # Sekmeleri oluştur
        self.setup_add_tab()
        self.setup_preview_tab()
        self.setup_edit_tab()
        
        # Pencere kapanırken temizlik
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def init_db(self):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS kelimeler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                turkce TEXT NOT NULL,
                arapca TEXT NOT NULL,
                resim_yolu TEXT,
                ses_yolu TEXT
            )
        """)
        conn.commit()
        conn.close()

    # =======================
    # SEKME 1: KELİME EKLEME
    # =======================
    def setup_add_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="Yeni Kelime Ekle")
        
        # Türkçe
        ttk.Label(frame, text="Türkçe Anlamı:", font=("Arial", 12)).pack(pady=5)
        self.ent_tr = ttk.Entry(frame, font=("Arial", 14), width=30)
        self.ent_tr.pack(pady=5)
        
        # Arapça
        ttk.Label(frame, text="Arapça Karşılığı:", font=("Arial", 12)).pack(pady=5)
        self.ent_ar = ttk.Entry(frame, font=("Arial", 14), width=30)
        self.ent_ar.pack(pady=5)
        
        # Resim Seçme
        self.lbl_img_path = ttk.Label(frame, text="Henüz resim seçilmedi", foreground="gray")
        self.lbl_img_path.pack(pady=5)
        btn_select_img = ttk.Button(frame, text="Resim Seç", command=self.select_image)
        btn_select_img.pack(pady=5)
        self.selected_image_path = None
        
        # Kaydet Butonu
        btn_save = ttk.Button(frame, text="Kelimeyi Kaydet", command=self.save_word_threaded)
        btn_save.pack(pady=20)
        
        self.lbl_status = ttk.Label(frame, text="", foreground="green")
        self.lbl_status.pack()

    def select_image(self):
        filename = filedialog.askopenfilename(filetypes=[("Resim Dosyaları", "*.jpg *.jpeg *.png *.bmp")])
        if filename:
            self.selected_image_path = filename
            name = os.path.basename(filename)
            self.lbl_img_path.config(text=f"Seçilen: {name}", foreground="black")

    def save_word_threaded(self):
        tr = self.ent_tr.get().strip()
        ar = self.ent_ar.get().strip()
        
        if not tr or not ar:
            messagebox.showwarning("Uyarı", "Lütfen Türkçe ve Arapça alanlarını doldurun.")
            return

        # UI'yi kilitle
        self.lbl_status.config(text="Ses dosyası oluşturuluyor, lütfen bekleyin...", foreground="blue")
        self.root.update()
        
        # Thread başlat
        t = threading.Thread(target=self.task_save, args=(tr, ar))
        t.start()

    def task_save(self, tr, ar):
        try:
            # Ses oluştur
            audio_filename = f"word_{int(time.time())}.mp3"
            audio_path = os.path.join(AUDIO_DIR, audio_filename)
            
            tts = gTTS(text=ar, lang='ar', slow=False)
            tts.save(audio_path)
            
            # Resmi kopyala (isteğe bağlı, şimdilik yolu saklıyoruz)
            img_path = self.selected_image_path if self.selected_image_path else ""
            
            # Veritabanına ekle
            conn = sqlite3.connect(DB_NAME)
            cursor = conn.cursor()
            cursor.execute("INSERT INTO kelimeler (turkce, arapca, resim_yolu, ses_yolu) VALUES (?, ?, ?, ?)",
                           (tr, ar, img_path, audio_path))
            conn.commit()
            conn.close()
            
            # Başarı mesajını ana thread'de göster
            self.root.after(0, lambda: self.finalize_save(tr))
            
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Hata", f"Ses oluşturma hatası: {str(e)}"))
            self.root.after(0, lambda: self.lbl_status.config(text="Hata oluştu!", foreground="red"))

    def finalize_save(self, tr):
        self.ent_tr.delete(0, tk.END)
        self.ent_ar.delete(0, tk.END)
        self.selected_image_path = None
        self.lbl_img_path.config(text="Henüz resim seçilmedi", foreground="gray")
        self.lbl_status.config(text=f"'{tr}' başarıyla kaydedildi!", foreground="green")
        self.refresh_edit_list() # Edit listesini güncelle

    # =======================
    # SEKME 2: ÖNİZLEME & DİNLEME
    # =======================
    def setup_preview_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="Önizleme ve Dinleme")
        
        # Kontrol Butonları
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=10)
        
        ttk.Button(btn_frame, text="Listeyi Yenile", command=self.load_preview_list).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Önceki", command=self.prev_word).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Ses Çal / Duraklat", command=self.toggle_play).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Sonraki", command=self.next_word).pack(side=tk.LEFT, padx=5)
        
        self.lbl_counter = ttk.Label(frame, text="0 / 0", font=("Arial", 10))
        self.lbl_counter.pack()

        # Gösterim Alanı (Frame içinde)
        self.display_frame = ttk.Frame(frame, relief="sunken", borderwidth=2)
        self.display_frame.pack(pady=20, fill="both", expand=True)
        
        # Resim Alanı (Label Frame içinde olacak)
        self.img_container = ttk.Frame(self.display_frame, width=400, height=300)
        self.img_container.pack(pady=10)
        self.img_container.pack_propagate(False) # Boyutu sabitle
        
        self.lbl_preview_img = ttk.Label(self.img_container, text="[Resim Yok]", anchor="center")
        self.lbl_preview_img.pack(fill="both", expand=True)
        
        # Yazı Alanı
        self.lbl_preview_tr = ttk.Label(self.display_frame, text="Türkçe", font=("Arial", 16, "bold"))
        self.lbl_preview_tr.pack(pady=5)
        
        self.lbl_preview_ar = ttk.Label(self.display_frame, text="Arapça", font=("Arial", 18, "bold"), foreground="blue")
        self.lbl_preview_ar.pack(pady=5)

        self.preview_list = []
        self.current_preview_index = -1
        self.current_photo = None # Referans tutmak için

    def load_preview_list(self):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT id, turkce, arapca, resim_yolu, ses_yolu FROM kelimeler")
        self.preview_list = cursor.fetchall()
        conn.close()
        
        if self.preview_list:
            self.current_preview_index = 0
            self.show_current_preview()
        else:
            self.clear_preview_display()
            self.lbl_counter.config(text="0 / 0")

    def clear_preview_display(self):
        self.lbl_preview_img.config(text="[Resim Yok]", image="")
        self.lbl_preview_tr.config(text="Türkçe")
        self.lbl_preview_ar.config(text="Arapça")
        self.current_photo = None

    def show_current_preview(self):
        if not self.preview_list:
            return
            
        item = self.preview_list[self.current_preview_index]
        _, tr, ar, img_path, audio_path = item
        
        self.lbl_preview_tr.config(text=tr)
        self.lbl_preview_ar.config(text=ar)
        self.lbl_counter.config(text=f"{self.current_preview_index + 1} / {len(self.preview_list)}")
        
        # Resmi yükle
        if img_path and os.path.exists(img_path):
            try:
                img = Image.open(img_path)
                # Frame boyutuna göre yeniden boyutlandır
                container_w = self.img_container.winfo_width()
                container_h = self.img_container.winfo_height()
                
                # Eğer henüz render edilmediyse varsayılan boyut
                if container_w <= 1: container_w = 400
                if container_h <= 1: container_h = 300
                
                img.thumbnail((container_w, container_h))
                self.current_photo = ImageTk.PhotoImage(img)
                self.lbl_preview_img.config(image=self.current_photo, text="")
            except Exception as e:
                self.lbl_preview_img.config(text="[Resim Yüklenemedi]", image="")
        else:
            self.lbl_preview_img.config(text="[Resim Yok]", image="")
            
        # Otomatik ses çalma isteği (opsiyonel, şimdilik butona bıraktık)
        # self.play_audio(audio_path)

    def next_word(self):
        if not self.preview_list: return
        self.current_preview_index = (self.current_preview_index + 1) % len(self.preview_list)
        self.show_current_preview()

    def prev_word(self):
        if not self.preview_list: return
        self.current_preview_index = (self.current_preview_index - 1) % len(self.preview_list)
        self.show_current_preview()

    def toggle_play(self):
        if not self.preview_list:
            return
        item = self.preview_list[self.current_preview_index]
        audio_path = item[4]
        
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
            self.is_playing = False
        else:
            if audio_path and os.path.exists(audio_path):
                try:
                    pygame.mixer.music.load(audio_path)
                    pygame.mixer.music.play()
                    self.is_playing = True
                except Exception as e:
                    messagebox.showerror("Hata", f"Ses çalınamadı: {e}")

    # =======================
    # SEKME 3: DÜZENLEME & SİLME
    # =======================
    def setup_edit_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="Düzenle / Sil")
        
        # Liste
        columns = ("ID", "Türkçe", "Arapça")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", height=10)
        self.tree.heading("ID", text="ID")
        self.tree.heading("Türkçe", text="Türkçe")
        self.tree.heading("Arapça", text="Arapça")
        self.tree.column("ID", width=50)
        self.tree.column("Türkçe", width=200)
        self.tree.column("Arapça", width=200)
        
        self.tree.pack(pady=10, fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_edit_select)
        
        # Düzenleme Alanları
        edit_frame = ttk.LabelFrame(frame, text="Seçili Kelimeyi Düzenle")
        edit_frame.pack(pady=10, fill="x", padx=10)
        
        ttk.Label(edit_frame, text="Türkçe:").grid(row=0, column=0, padx=5, pady=5)
        self.edit_ent_tr = ttk.Entry(edit_frame)
        self.edit_ent_tr.grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(edit_frame, text="Arapça:").grid(row=1, column=0, padx=5, pady=5)
        self.edit_ent_ar = ttk.Entry(edit_frame)
        self.edit_ent_ar.grid(row=1, column=1, padx=5, pady=5)
        
        ttk.Label(edit_frame, text="Resim:").grid(row=2, column=0, padx=5, pady=5)
        self.edit_lbl_img = ttk.Label(edit_frame, text="-", wraplength=300)
        self.edit_lbl_img.grid(row=2, column=1, padx=5, pady=5, sticky="w")
        btn_change_img = ttk.Button(edit_frame, text="Resim Değiştir", command=self.change_edit_image)
        btn_change_img.grid(row=2, column=2, padx=5, pady=5)
        
        # Butonlar
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=10)
        ttk.Button(btn_frame, text="Güncelle", command=self.update_word).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="Sil", command=self.delete_word).pack(side=tk.LEFT, padx=10)
        
        self.edit_current_id = None
        self.edit_new_image_path = None # None ise değiştirilmiyor demektir

    def refresh_edit_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT id, turkce, arapca FROM kelimeler")
        for row in cursor.fetchall():
            self.tree.insert("", tk.END, values=row)
        conn.close()

    def on_edit_select(self, event):
        selected = self.tree.selection()
        if not selected:
            return
        
        item = self.tree.item(selected[0])
        word_id = item['values'][0]
        
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT turkce, arapca, resim_yolu FROM kelimeler WHERE id=?", (word_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            self.edit_current_id = word_id
            self.edit_ent_tr.delete(0, tk.END)
            self.edit_ent_tr.insert(0, row[0])
            self.edit_ent_ar.delete(0, tk.END)
            self.edit_ent_ar.insert(0, row[1])
            
            if row[2]:
                self.edit_lbl_img.config(text=os.path.basename(row[2]))
            else:
                self.edit_lbl_img.config(text="Resim yok")
            self.edit_new_image_path = None # Reset

    def change_edit_image(self):
        if not self.edit_current_id:
            messagebox.showwarning("Uyarı", "Lütfen önce listeden bir kelime seçin.")
            return
        filename = filedialog.askopenfilename(filetypes=[("Resim Dosyaları", "*.jpg *.jpeg *.png *.bmp")])
        if filename:
            self.edit_new_image_path = filename
            self.edit_lbl_img.config(text=os.path.basename(filename) + " (Yeni)")

    def update_word(self):
        if not self.edit_current_id:
            messagebox.showwarning("Uyarı", "Güncellenecek kelime seçilmedi.")
            return
            
        tr = self.edit_ent_tr.get().strip()
        ar = self.edit_ent_ar.get().strip()
        
        if not tr or not ar:
            messagebox.showerror("Hata", "Alanlar boş olamaz.")
            return
            
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Eğer Arapça değiştiyse yeni ses oluştur
        cursor.execute("SELECT arapca, ses_yolu FROM kelimeler WHERE id=?", (self.edit_current_id,))
        old_data = cursor.fetchone()
        old_ar, old_audio = old_data
        
        new_audio_path = old_audio
        if ar != old_ar:
            # Yeni ses oluştur
            try:
                audio_filename = f"word_{int(time.time())}_edit.mp3"
                new_audio_path = os.path.join(AUDIO_DIR, audio_filename)
                tts = gTTS(text=ar, lang='ar', slow=False)
                tts.save(new_audio_path)
            except Exception as e:
                messagebox.showerror("Hata", f"Ses oluşturulamadı: {e}")
                conn.close()
                return
        
        # Resmi güncelle
        final_img_path = old_data[0] # Placeholder, aşağıda düzeltilecek
        # Aslında resim yolunu da çekmek lazım, basitleştirmek için tekrar sorgu atalım ya da tutalım
        # Daha temiz olması için başta resim yolunu da çekelim ama şimdilik ID ile güncelleyelim
        
        # Resim yolu güncellemesi
        if self.edit_new_image_path:
            img_to_save = self.edit_new_image_path
        else:
            # Eski resmi bul
            cursor.execute("SELECT resim_yolu FROM kelimeler WHERE id=?", (self.edit_current_id,))
            img_to_save = cursor.fetchone()[0]
            
        cursor.execute("""
            UPDATE kelimeler 
            SET turkce=?, arapca=?, resim_yolu=?, ses_yolu=? 
            WHERE id=?
        """, (tr, ar, img_to_save, new_audio_path, self.edit_current_id))
        
        conn.commit()
        conn.close()
        
        messagebox.showinfo("Başarılı", "Kelime güncellendi.")
        self.refresh_edit_list()
        self.load_preview_list() # Önizlemeyi de güncelle

    def delete_word(self):
        if not self.edit_current_id:
            messagebox.showwarning("Uyarı", "Silinecek kelime seçilmedi.")
            return
            
        if messagebox.askyesno("Onay", "Bu kelimeyi silmek istediğinize emin misiniz?"):
            conn = sqlite3.connect(DB_NAME)
            cursor = conn.cursor()
            
            # Dosyaları silmek istersek (opsiyonel)
            cursor.execute("SELECT ses_yolu, resim_yolu FROM kelimeler WHERE id=?", (self.edit_current_id,))
            row = cursor.fetchone()
            if row:
                s_path, i_path = row
                if s_path and os.path.exists(s_path):
                    try: os.remove(s_path)
                    except: pass
                # Resimleri silmeyelim, kullanıcı başka yerde kullanıyor olabilir
            
            cursor.execute("DELETE FROM kelimeler WHERE id=?", (self.edit_current_id,))
            conn.commit()
            conn.close()
            
            self.refresh_edit_list()
            self.load_preview_list()
            self.edit_current_id = None
            self.edit_ent_tr.delete(0, tk.END)
            self.edit_ent_ar.delete(0, tk.END)
            self.edit_lbl_img.config(text="-")

    def on_closing(self):
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()