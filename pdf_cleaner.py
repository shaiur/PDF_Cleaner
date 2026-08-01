import os
import sys
import io
import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import fitz  # PyMuPDF
from PIL import Image
import pytesseract

# Explicitly set the path to the Tesseract executable on Windows
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def find_exact_text_rects(page, search_terms):
    """
    Finds bounding boxes for exact word matches in native PDF text.
    """
    rects_to_redact = []
    words = page.get_text("words") 
    
    for term in search_terms:
        term_words = term.split()
        num_term_words = len(term_words)
        
        for i in range(len(words) - num_term_words + 1):
            match = True
            for j in range(num_term_words):
                pdf_word = words[i+j][4]
                target_word = term_words[j]
                
                clean_pdf = "".join(c for c in pdf_word if c.isalnum())
                clean_target = "".join(c for c in target_word if c.isalnum())
                
                if clean_pdf != clean_target:
                    match = False
                    break
            
            if match:
                r = fitz.Rect(words[i][:4])
                for j in range(1, num_term_words):
                    r = r | fitz.Rect(words[i+j][:4])
                rects_to_redact.append(r)
                
    return rects_to_redact

def perform_ocr_redaction(page, search_terms):
    """
    Converts page to image, runs OCR, and redacts exact word matches.
    """
    redaction_triggered = False
    zoom = 2 
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    
    try:
        ocr_data = pytesseract.image_to_data(img, lang='heb+eng', output_type=pytesseract.Output.DICT)
    except Exception as e:
        print(f"  [Error] OCR execution failed: {e}")
        return False

    n_boxes = len(ocr_data['text'])
    
    for term in search_terms:
        term_words = term.split()
        num_term_words = len(term_words)
        
        for i in range(n_boxes - num_term_words + 1):
            match = True
            for j in range(num_term_words):
                ocr_word = ocr_data['text'][i+j].strip()
                target_word = term_words[j]
                
                clean_ocr = "".join(c for c in ocr_word if c.isalnum())
                clean_target = "".join(c for c in target_word if c.isalnum())
                
                if not clean_ocr or clean_ocr != clean_target:
                    match = False
                    break
            
            if match:
                x0 = ocr_data['left'][i]
                y0 = ocr_data['top'][i]
                w0 = ocr_data['width'][i]
                h0 = ocr_data['height'][i]
                
                r = fitz.Rect(x0 / zoom, y0 / zoom, (x0 + w0) / zoom, (y0 + h0) / zoom)
                
                for j in range(1, num_term_words):
                    x = ocr_data['left'][i+j]
                    y = ocr_data['top'][i+j]
                    w = ocr_data['width'][i+j]
                    h = ocr_data['height'][i+j]
                    r = r | fitz.Rect(x / zoom, y / zoom, (x + w) / zoom, (y + h) / zoom)
                
                page.add_redact_annot(r, fill=(0, 0, 0))
                redaction_triggered = True

    return redaction_triggered


    """
    Main processing loop with Smart Fallback for mixed PDF types.
    """
    if not file_paths or not search_terms:
        return

    print(f"\n[Start] Processing {len(file_paths)} files...")
    print(f"[Search Strings] {search_terms}")
    if deep_scan:
        print("[Config] Deep Scan (Smart Fallback) mode enabled\n")
    else:
        print("\n")

    for file_path in file_paths:
        try:
            doc = fitz.open(file_path)
            file_redacted = False
            
            for page_num, page in enumerate(doc, start=1):
                page_redacted = False
                
                text_content = page.get_text().strip()
                image_list = page.get_images()
                
                # Step 1: Check obvious heuristic (pure image, no text)
                if len(text_content) < 10 and len(image_list) > 0:
                    print(f"  [Scan] Classic image detected on page {page_num} in file: {os.path.basename(file_path)}")
                    page_redacted = perform_ocr_redaction(page, search_terms)
                else:
                    # Step 2: Try fast native text match first
                    rects = find_exact_text_rects(page, search_terms)
                    if rects:
                        for rect in rects:
                            page.add_redact_annot(rect, fill=(0, 0, 0))
                        page_redacted = True
                        
                    # Step 3: Smart Fallback! If native failed, user requested deep scan, and there is an image.
                    if not page_redacted and deep_scan and len(image_list) > 0:
                        print(f"  [Deep Scan] Text not found, running special OCR on page {page_num} in file: {os.path.basename(file_path)}")
                        page_redacted = perform_ocr_redaction(page, search_terms)
                
                if page_redacted:
                    page.apply_redactions()
                    file_redacted = True

            if file_redacted:
                dir_name, file_name = os.path.split(file_path)
                name, ext = os.path.splitext(file_name)
                new_file_name = f"{name}_clean{ext}"
                output_path = os.path.join(dir_name, new_file_name)
                
                doc.save(output_path, garbage=3, deflate=True)
                print(f"[Success] Clean file created: {new_file_name}")
            else:
                print(f"[Skipped] Target strings not found in file: {os.path.basename(file_path)}")
                 
            doc.close()
            
        except Exception as e:
            print(f"[Error] Failed on file {os.path.basename(file_path)}. Details: {e}")

    print("\n[Finished] Process completed!")

    status_label.config(text="Operation completed successfully!", fg="green")
    messagebox.showinfo("Process Complete", "File processing finished successfully!")
    
    root.btn_file.config(state="normal")
    root.btn_folder.config(state="normal")
def redact_pdf_files(file_paths, search_terms, deep_scan, status_label, root):
    """
    Main processing loop with Smart Fallback for mixed PDF types.
    """
    if not file_paths or not search_terms:
        return

    print(f"\n[Start] Processing {len(file_paths)} files...")
    print(f"[Search Strings] {search_terms}")
    if deep_scan:
        print("[Config] Deep Scan (Smart Fallback) mode enabled\n")
    else:
        print("\n")

    for file_path in file_paths:
        try:
            doc = fitz.open(file_path)
            file_redacted = False
            
            for page_num, page in enumerate(doc, start=1):
                page_redacted = False
                
                text_content = page.get_text().strip()
                image_list = page.get_images()
                
                # Step 1: Check obvious heuristic (pure image, no text)
                if len(text_content) < 10 and len(image_list) > 0:
                    print(f"  [Scan] Classic image detected on page {page_num} in file: {os.path.basename(file_path)}")
                    page_redacted = perform_ocr_redaction(page, search_terms)
                else:
                    # Step 2: Try fast native text match first
                    rects = find_exact_text_rects(page, search_terms)
                    if rects:
                        for rect in rects:
                            page.add_redact_annot(rect, fill=(0, 0, 0))
                        page_redacted = True
                        
                    # Step 3: Smart Fallback! If native failed, and user requested deep scan
                    # Removed the image_list length restriction to catch vector-based files
                    if not page_redacted and deep_scan:
                        print(f"  [Deep Scan] Native search found nothing, running OCR on page {page_num} in file: {os.path.basename(file_path)}")
                        page_redacted = perform_ocr_redaction(page, search_terms)
                
                if page_redacted:
                    page.apply_redactions()
                    file_redacted = True

            if file_redacted:
                dir_name, file_name = os.path.split(file_path)
                name, ext = os.path.splitext(file_name)
                new_file_name = f"{name}_clean{ext}"
                output_path = os.path.join(dir_name, new_file_name)
                
                doc.save(output_path, garbage=3, deflate=True)
                print(f"[Success] Clean file created: {new_file_name}")
            else:
                print(f"[Skipped] Target strings not found in file: {os.path.basename(file_path)}")
                 
            doc.close()
            
        except Exception as e:
            print(f"[Error] Failed on file {os.path.basename(file_path)}. Details: {e}")

    print("\n[Finished] Process completed!")

    status_label.config(text="Operation completed successfully!", fg="green")
    messagebox.showinfo("Process Complete", "File processing finished successfully!")
    
    root.btn_file.config(state="normal")
    root.btn_folder.config(state="normal")

def start_gui():
    """
    Constructs the Tkinter graphical user interface.
    """
    root = tk.Tk()
    root.title("PDF Redaction Tool")
    root.geometry("600x420") 
    root.eval('tk::PlaceWindow . center')

    lbl_title = tk.Label(root, text="PDF Sensitive Data Redaction", font=("Arial", 16, "bold"))
    lbl_title.pack(pady=15)

    lbl_inst = tk.Label(root, text="Enter strings to redact (comma-separated):", font=("Arial", 12))
    lbl_inst.pack()

    entry_terms = tk.Entry(root, font=("Arial", 14), width=35)
    entry_terms.pack(pady=10)

    # Checkbox for Smart Fallback Deep Scan
    deep_scan_var = tk.BooleanVar()
    chk_deep_scan = tk.Checkbutton(root, text="Deep Scan (Recommended for mixed folders with stubborn files)", 
                                   variable=deep_scan_var, font=("Arial", 10))
    chk_deep_scan.pack(pady=5)

    lbl_status = tk.Label(root, text="Waiting for action...", font=("Arial", 10))
    lbl_status.pack(pady=5)

    def trigger_redaction(is_folder):
        raw_terms = entry_terms.get()
        search_terms = [t.strip() for t in raw_terms.split(",") if t.strip()]
        
        if not search_terms:
            messagebox.showwarning("Error", "Please enter strings to redact in the text box.")
            return

        paths = []
        if is_folder:
            dir_path = filedialog.askdirectory(title="Select Folder")
            if dir_path:
                for f in os.listdir(dir_path):
                    if f.lower().endswith('.pdf') and not f.lower().endswith('_clean.pdf'):
                        paths.append(os.path.join(dir_path, f))
        else:
            file_paths = filedialog.askopenfilenames(title="Select PDF Files", filetypes=[("PDF Files", "*.pdf")])
            paths = list(file_paths)

        if not paths:
            return

        root.btn_file.config(state="disabled")
        root.btn_folder.config(state="disabled")
        lbl_status.config(text="Processing files, please wait...", fg="blue")
        root.update()
        
        is_deep_scan = deep_scan_var.get()
        threading.Thread(target=lambda: redact_pdf_files(paths, search_terms, is_deep_scan, lbl_status, root)).start()

    def close_app():
        root.destroy()
        os._exit(0) 

    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=10)

    root.btn_file = tk.Button(btn_frame, text="Select File", font=("Arial", 12), width=15, command=lambda: trigger_redaction(False), bg="#d9eAD3")
    root.btn_file.grid(row=0, column=0, padx=5)

    root.btn_folder = tk.Button(btn_frame, text="Select Folder", font=("Arial", 12), width=15, command=lambda: trigger_redaction(True), bg="#d9eAD3")
    root.btn_folder.grid(row=0, column=1, padx=5)

    btn_close = tk.Button(root, text="Close Application", font=("Arial", 11, "bold"), width=32, command=close_app, bg="#f4cccc")
    btn_close.pack(pady=15)

    root.mainloop()

if __name__ == "__main__":
    start_gui()