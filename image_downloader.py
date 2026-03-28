import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from icrawler.builtin import GoogleImageCrawler, BingImageCrawler
from icrawler import Crawler
import threading
import os
import re

class ImageDownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Resim İndirme Programı")
        self.root.geometry("700x600")
        
        # Anahtar kelime
        tk.Label(root, text="Aranacak Kelime(ler):").pack(pady=5)
        self.keyword_entry = tk.Entry(root, width=50)
        self.keyword_entry.pack()
        self.keyword_entry.insert(0, "superman steel man")
        
        # Klasör adı
        tk.Label(root, text="Kaydedilecek Klasör Adı:").pack(pady=5)
        self.folder_entry = tk.Entry(root, width=50)
        self.folder_entry.pack()
        self.folder_entry.insert(0, "stell")
        
        # Arama motoru seçimi
        tk.Label(root, text="Arama Motoru:").pack(pady=5)
        self.search_engine = tk.StringVar(value="google")
        ttk.Radiobutton(root, text="Google", variable=self.search_engine, value="google").pack()
        ttk.Radiobutton(root, text="Bing", variable=self.search_engine, value="bing").pack()
        
        # Boyut filtresi (MB)
        tk.Label(root, text="Minimum Boyut (MB):").pack(pady=5)
        self.min_size_entry = tk.Entry(root, width=10)
        self.min_size_entry.pack()
        self.min_size_entry.insert(0, "0.5")
        
        tk.Label(root, text="Maksimum Boyut (MB):").pack(pady=5)
        self.max_size_entry = tk.Entry(root, width=10)
        self.max_size_entry.pack()
        self.max_size_entry.insert(0, "3.0")
        
        # İndirme butonu
        self.download_btn = tk.Button(root, text="İndirmeyi Başlat", command=self.start_download)
        self.download_btn.pack(pady=20)
        
        # Log alanı
        tk.Label(root, text="İşlem Günlüğü:").pack(pady=5)
        self.log_text = scrolledtext.ScrolledText(root, width=80, height=15)
        self.log_text.pack()
        
        # İndirme klasörü varsayılan yolu
        self.base_download_path = os.path.join(os.getcwd(), "downloads")
        if not os.path.exists(self.base_download_path):
            os.makedirs(self.base_download_path)
    
    def log_message(self, message):
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
    
    def start_download(self):
        keyword = self.keyword_entry.get().strip()
        folder_name = self.folder_entry.get().strip()
        search_engine = self.search_engine.get()
        
        try:
            min_size = float(self.min_size_entry.get())
            max_size = float(self.max_size_entry.get())
        except ValueError:
            messagebox.showerror("Hata", "Lütfen geçerli sayısal boyut değerleri giriniz.")
            return
        
        if not keyword or not folder_name:
            messagebox.showerror("Hata", "Lütfen aranacak kelime ve klasör adını giriniz.")
            return
        
        # Thread içinde indirme işlemi
        thread = threading.Thread(target=self.download_images, args=(keyword, folder_name, search_engine, min_size, max_size))
        thread.start()
    
    def download_images(self, keyword, folder_name, search_engine, min_size_mb, max_size_mb):
        storage_path = os.path.join(self.base_download_path, folder_name)
        
        self.root.after(0, lambda: self.log_message(f"İşlem başlatıldı: '{keyword}' -> {storage_path}"))
        self.root.after(0, lambda: self.log_message(f"Filtre: {min_size_mb}MB - {max_size_mb}MB"))
        
        try:
            # Boyutları byte'a çevir
            min_size_bytes = min_size_mb * 1024 * 1024
            max_size_bytes = max_size_mb * 1024 * 1024
            
            # Crawler seçimi
            if search_engine == "google":
                crawler_class = GoogleImageCrawler
            else:
                crawler_class = BingImageCrawler
            
            # Crawler'ı doğru parametrelerle başlat
            # icrawler'da storage_path yerine 'storage' dict'i veya 'dir' parametresi kullanılır
            crawler = crawler_class(storage={'root_dir': storage_path})
            
            # Filtre fonksiyonu tanımla
            def size_filter(task):
                # task['file_size'] mevcut olmayabilir, bu durumda True dön
                file_size = task.get('file_size')
                if file_size is None:
                    return True  # Bilinmeyen boyutları indir
                return min_size_bytes <= file_size <= max_size_bytes
            
            # Filtreyi ekle
            crawler.filters.append(size_filter)
            
            # İndirme işlemi
            max_count = 100  # Maksimum 100 resim indir
            crawler.crawl(keyword=keyword, max_num=max_count)
            
            self.root.after(0, lambda: self.log_message("İndirme işlemi tamamlandı!"))
            self.root.after(0, lambda: messagebox.showinfo("Başarılı", f"Resimler {storage_path} klasörüne indirildi."))
        
        except Exception as e:
            error_msg = f"Hata oluştu: {str(e)}"
            self.root.after(0, lambda: self.log_message(error_msg))
            self.root.after(0, lambda: messagebox.showerror("Hata", error_msg))

if __name__ == "__main__":
    root = tk.Tk()
    app = ImageDownloaderApp(root)
    root.mainloop()
