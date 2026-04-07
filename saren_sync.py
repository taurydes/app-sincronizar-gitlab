import os
import re
import sys
import json
import shutil
import hashlib
import threading
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import quote as url_quote

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# ---------------------------------------------------------------------------
# Rutas de configuración
# ---------------------------------------------------------------------------
CONFIG_PATH = Path.home() / ".saren_sync_config.json"

DEFAULT_CONFIG = {
    "source_path": "",
    "target_path": "",
    "git_user": "",
    "git_email": "",
    "git_password": "",
    "remote_name": "saren",
    "ignore_folders": (
        ".git,node_modules,__pycache__,.idea,.vscode,"
        "dist,.claude,.github,env,.gitlab-ci.yml,"
        "package-lock.json,.env,docker,Dockerfile,"
        "docker-compose.yml,docker-compose.yaml"
    ),
}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def md5_of_file(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            merged = dict(DEFAULT_CONFIG)
            merged.update(data)
            return merged
        except Exception:
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg: dict):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def get_diff(source: str, target: str, ignore_list: list) -> list:
    """Recorre source recursivamente y clasifica archivos como MOD o NEW."""
    results = []
    for root, dirs, files in os.walk(source):
        dirs[:] = [d for d in dirs if d not in ignore_list]
        rel_root = os.path.relpath(root, source)

        for fname in files:
            # Ignorar archivos individuales que estén en la lista
            if fname in ignore_list:
                continue

            src_file = os.path.join(root, fname)
            rel_path = os.path.join(rel_root, fname) if rel_root != "." else fname
            dst_file = os.path.join(target, rel_path)

            if os.path.exists(dst_file):
                if md5_of_file(src_file) != md5_of_file(dst_file):
                    results.append((rel_path, "MOD"))
            else:
                results.append((rel_path, "NEW"))

    return results


def build_remote_url_with_creds(original_url: str, user: str, password: str) -> str:
    if original_url.startswith("https://"):
        rest = original_url[len("https://"):]
        return f"https://{user}:{password}@{rest}"
    if original_url.startswith("http://"):
        rest = original_url[len("http://"):]
        return f"http://{user}:{password}@{rest}"
    return original_url


def get_remote_url(target: str, remote: str) -> str:
    result = subprocess.run(
        ["git", "-C", target, "remote", "get-url", remote],
        capture_output=True, text=True, encoding="utf-8",
    )
    return result.stdout.strip()


def sanitize_output(text: str, password: str) -> str:
    if not password:
        return text
    text = text.replace(password, "***")
    encoded = url_quote(password, safe="")
    if encoded != password:
        text = text.replace(encoded, "***")
    return text


def validate_branch(branch: str) -> str:
    if not branch or branch.startswith("-"):
        raise ValueError(f"Nombre de rama inválido: {branch!r}")
    if not re.match(r'^[a-zA-Z0-9._\-/]+$', branch):
        raise ValueError(f"Nombre de rama contiene caracteres no permitidos: {branch!r}")
    result = subprocess.run(
        ["git", "check-ref-format", "--branch", branch],
        capture_output=True,
    )
    if result.returncode != 0:
        raise ValueError(f"Rama rechazada por git: {branch!r}")
    return branch


def validate_remote_name(name: str) -> str:
    if not name or name.startswith("-"):
        raise ValueError(f"Nombre de remote inválido: {name!r}")
    if not re.match(r'^[a-zA-Z0-9_\-]+$', name):
        raise ValueError(f"Nombre de remote contiene caracteres no permitidos: {name!r}")
    return name


def is_git_repo(path: str) -> bool:
    result = subprocess.run(
        ["git", "-C", path, "rev-parse", "--git-dir"],
        capture_output=True,
    )
    return result.returncode == 0


def has_upstream(target: str, branch: str) -> bool:
    result = subprocess.run(
        ["git", "-C", target, "rev-parse", "--abbrev-ref", "--symbolic-full-name",
         f"{branch}@{{u}}"],
        capture_output=True,
    )
    return result.returncode == 0


# ---------------------------------------------------------------------------
# Aplicacion principal
# ---------------------------------------------------------------------------

class SarenSyncApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Saren Sync")
        self.geometry("800x680")
        self.resizable(False, False)

        self._set_icon()
        self._build_ui()
        self._load_config_into_ui()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _set_icon(self):
        try:
            base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            ico = os.path.join(base, "icon.ico")
            if os.path.exists(ico):
                self.iconbitmap(ico)
        except Exception:
            pass

    def _build_ui(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self._tab_config = ttk.Frame(notebook)
        self._tab_sync   = ttk.Frame(notebook)

        notebook.add(self._tab_config, text="  Configuracion  ")
        notebook.add(self._tab_sync,   text="  Sincronizar  ")

        self._build_tab_config()
        self._build_tab_sync()

    # ------------------------------------------------------------------
    # Tab 1 — Configuracion
    # ------------------------------------------------------------------

    def _build_tab_config(self):
        frame = self._tab_config
        pad   = {"padx": 10, "pady": 5}

        def labeled_row(row, label_text, with_browse=False):
            ttk.Label(frame, text=label_text, anchor="w").grid(
                row=row, column=0, sticky="w", **pad
            )
            var   = tk.StringVar()
            entry = ttk.Entry(frame, textvariable=var, width=55)
            entry.grid(row=row, column=1, sticky="ew", **pad)
            if with_browse:
                ttk.Button(
                    frame, text="Examinar",
                    command=lambda v=var: self._browse_dir(v)
                ).grid(row=row, column=2, sticky="w", padx=(0, 10), pady=5)
            return var, entry

        self.var_source,   _ = labeled_row(0, "Ruta origen:",   with_browse=True)
        self.var_target,   _ = labeled_row(1, "Ruta destino:",  with_browse=True)
        self.var_git_user, _ = labeled_row(2, "Usuario Git:")
        self.var_git_email,_ = labeled_row(3, "Correo Git:")

        # Contrasena con ojo
        ttk.Label(frame, text="Contrasena Git:", anchor="w").grid(
            row=4, column=0, sticky="w", **pad
        )
        self.var_git_password = tk.StringVar()
        self._pwd_entry = ttk.Entry(
            frame, textvariable=self.var_git_password, width=55, show="*"
        )
        self._pwd_entry.grid(row=4, column=1, sticky="ew", **pad)
        self._show_pwd = False
        self._eye_btn  = ttk.Button(frame, text="Mostrar", command=self._toggle_password)
        self._eye_btn.grid(row=4, column=2, sticky="w", padx=(0, 10), pady=5)

        self.var_remote, _ = labeled_row(5, "Nombre remote:")

        # Campo ignorar con boton restaurar default
        ttk.Label(frame, text="Ignorar:", anchor="w").grid(
            row=6, column=0, sticky="nw", **pad
        )
        self.var_ignore = tk.StringVar()
        ignore_entry = ttk.Entry(frame, textvariable=self.var_ignore, width=55)
        ignore_entry.grid(row=6, column=1, sticky="ew", **pad)
        ttk.Button(
            frame, text="Restaurar",
            command=self._restore_ignore_default
        ).grid(row=6, column=2, sticky="w", padx=(0, 10), pady=5)

        ttk.Label(
            frame,
            text="Carpetas y archivos separados por coma. Aplica a nombres, no rutas completas.",
            foreground="gray", wraplength=420, justify="left"
        ).grid(row=7, column=1, sticky="w", padx=10)

        ttk.Button(
            frame, text="Guardar configuracion",
            command=self._save_config_from_ui
        ).grid(row=8, column=1, sticky="w", **pad)

        frame.columnconfigure(1, weight=1)

    def _browse_dir(self, var: tk.StringVar):
        path = filedialog.askdirectory(initialdir=var.get() or "/")
        if path:
            var.set(path)

    def _toggle_password(self):
        self._show_pwd = not self._show_pwd
        self._pwd_entry.config(show="" if self._show_pwd else "*")
        self._eye_btn.config(text="Ocultar" if self._show_pwd else "Mostrar")

    def _restore_ignore_default(self):
        self.var_ignore.set(DEFAULT_CONFIG["ignore_folders"])

    # ------------------------------------------------------------------
    # Tab 2 — Sincronizar
    # ------------------------------------------------------------------

    def _build_tab_sync(self):
        frame = self._tab_sync

        top = ttk.Frame(frame)
        top.pack(fill="x", padx=10, pady=8)

        ttk.Label(top, text="Rama destino:").pack(side="left")
        self.var_branch = tk.StringVar(value="main")
        ttk.Entry(top, textvariable=self.var_branch, width=25).pack(side="left", padx=6)
        ttk.Button(top, text="Detectar rama actual", command=self._detect_branch).pack(side="left")
        ttk.Button(top, text="Abrir carpeta destino", command=self._open_target_folder).pack(side="right")

        log_frame = ttk.Frame(frame)
        log_frame.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        self.log = scrolledtext.ScrolledText(
            log_frame, bg="#1e1e1e", fg="#ffffff",
            font=("Consolas", 10), state="disabled", wrap="word",
        )
        self.log.pack(fill="both", expand=True)
        self.log.tag_config("INFO",  foreground="#ffffff")
        self.log.tag_config("MOD",   foreground="#ffcc00")
        self.log.tag_config("NEW",   foreground="#00ccff")
        self.log.tag_config("OK",    foreground="#00cc44")
        self.log.tag_config("ERROR", foreground="#ff4444")

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill="x", padx=10, pady=4)

        self._btn_compare = ttk.Button(
            btn_frame, text="Comparar proyectos", command=self._run_compare
        )
        self._btn_compare.pack(side="left", padx=(0, 8))

        self._btn_sync = ttk.Button(
            btn_frame, text="Sincronizar y subir", command=self._run_sync_confirm
        )
        self._btn_sync.pack(side="left")

        self._status_var = tk.StringVar(value="Listo.")
        ttk.Label(frame, textvariable=self._status_var, anchor="w", relief="sunken").pack(
            fill="x", padx=10, pady=(0, 6)
        )

    # ------------------------------------------------------------------
    # Helpers de log
    # ------------------------------------------------------------------

    def _log(self, text: str, tag: str = "INFO"):
        self.log.config(state="normal")
        self.log.insert("end", text + "\n", tag)
        self.log.see("end")
        self.log.config(state="disabled")

    def _log_clear(self):
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")

    def _set_status(self, text: str):
        self._status_var.set(text)

    # ------------------------------------------------------------------
    # Config helpers
    # ------------------------------------------------------------------

    def _collect_config(self) -> dict:
        return {
            "source_path":    self.var_source.get().strip(),
            "target_path":    self.var_target.get().strip(),
            "git_user":       self.var_git_user.get().strip(),
            "git_email":      self.var_git_email.get().strip(),
            "git_password":   self.var_git_password.get(),
            "remote_name":    self.var_remote.get().strip(),
            "ignore_folders": self.var_ignore.get().strip(),
        }

    def _load_config_into_ui(self):
        cfg = load_config()
        self.var_source.set(cfg.get("source_path", ""))
        self.var_target.set(cfg.get("target_path", ""))
        self.var_git_user.set(cfg.get("git_user", ""))
        self.var_git_email.set(cfg.get("git_email", ""))
        self.var_git_password.set(cfg.get("git_password", ""))
        self.var_remote.set(cfg.get("remote_name", "saren"))
        self.var_ignore.set(cfg.get("ignore_folders", DEFAULT_CONFIG["ignore_folders"]))

    def _save_config_from_ui(self):
        save_config(self._collect_config())
        messagebox.showinfo("Saren Sync", "Configuracion guardada correctamente.")

    # ------------------------------------------------------------------
    # Acciones tab 2
    # ------------------------------------------------------------------

    def _detect_branch(self):
        target = self._collect_config()["target_path"]
        if not target or not os.path.isdir(target):
            messagebox.showerror("Error", "La ruta destino no existe o no esta configurada.")
            return
        result = subprocess.run(
            ["git", "-C", target, "branch", "--show-current"],
            capture_output=True, text=True, encoding="utf-8",
        )
        branch = result.stdout.strip()
        if branch:
            self.var_branch.set(branch)
            self._set_status(f"Rama detectada: {branch}")
        else:
            messagebox.showwarning("Saren Sync", "No se pudo detectar la rama actual.")

    def _open_target_folder(self):
        target = self._collect_config()["target_path"]
        if target and os.path.isdir(target):
            os.startfile(target)
        else:
            messagebox.showerror("Error", "La ruta destino no existe o no esta configurada.")

    def _set_buttons_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self._btn_compare.config(state=state)
        self._btn_sync.config(state=state)

    # ------------------------------------------------------------------
    # Comparar
    # ------------------------------------------------------------------

    def _run_compare(self):
        self._log_clear()
        self._set_buttons_enabled(False)
        threading.Thread(
            target=self._compare_worker, args=(self._collect_config(),), daemon=True
        ).start()

    def _compare_worker(self, cfg: dict):
        source = cfg["source_path"]
        target = cfg["target_path"]
        ignore = [f.strip() for f in cfg["ignore_folders"].split(",") if f.strip()]

        self._log("=== Comparacion de proyectos ===", "INFO")
        self._log(f"Ignorando: {', '.join(ignore)}", "INFO")

        if not os.path.isdir(source):
            self._log(f"ERROR: ruta origen no existe: {source}", "ERROR")
            self._set_buttons_enabled(True)
            return
        if not os.path.isdir(target):
            self._log(f"ERROR: ruta destino no existe: {target}", "ERROR")
            self._set_buttons_enabled(True)
            return

        self._set_status("Analizando diferencias...")
        diff = get_diff(source, target, ignore)

        if not diff:
            self._log("Sin diferencias. Los proyectos estan sincronizados.", "OK")
        else:
            mod_count = sum(1 for _, s in diff if s == "MOD")
            new_count = sum(1 for _, s in diff if s == "NEW")
            for rel_path, status in diff:
                self._log(f"  [{status}] {rel_path}", status)
            self._log(f"\nTotal: {mod_count} modificado(s), {new_count} nuevo(s).", "INFO")

        self._set_status("Comparacion completada.")
        self._set_buttons_enabled(True)

    # ------------------------------------------------------------------
    # Sincronizar y subir
    # ------------------------------------------------------------------

    def _run_sync_confirm(self):
        cfg    = self._collect_config()
        branch = self.var_branch.get().strip()
        if not branch:
            messagebox.showerror("Error", "Especifica una rama destino.")
            return
        if not messagebox.askyesno(
            "Confirmar sincronizacion",
            f"Copiar archivos modificados/nuevos hacia:\n{cfg['target_path']}\n\n"
            f"y hacer push a '{cfg['remote_name']}/{branch}'?",
        ):
            return
        self._log_clear()
        self._set_buttons_enabled(False)
        threading.Thread(
            target=self._sync_worker, args=(cfg, branch), daemon=True
        ).start()

    def _sync_worker(self, cfg: dict, branch: str):
        source       = cfg["source_path"]
        target       = cfg["target_path"]
        git_user     = cfg["git_user"]
        git_email    = cfg["git_email"]
        git_password = cfg["git_password"]
        remote_name  = cfg["remote_name"]
        ignore       = [f.strip() for f in cfg["ignore_folders"].split(",") if f.strip()]

        self._log("=== Sincronizacion iniciada ===", "INFO")
        self._log(f"Ignorando: {', '.join(ignore)}", "INFO")

        try:
            branch      = validate_branch(branch)
            remote_name = validate_remote_name(remote_name)
        except ValueError as exc:
            self._log(f"ERROR de validacion: {exc}", "ERROR")
            self._set_buttons_enabled(True)
            return

        if not os.path.isdir(source):
            self._log(f"ERROR: ruta origen no existe: {source}", "ERROR")
            self._set_buttons_enabled(True)
            return
        if not os.path.isdir(target):
            self._log(f"ERROR: ruta destino no existe: {target}", "ERROR")
            self._set_buttons_enabled(True)
            return
        if not is_git_repo(target):
            self._log(f"ERROR: el destino no es un repositorio Git válido: {target}", "ERROR")
            self._set_buttons_enabled(True)
            return

        self._set_status("Analizando diferencias...")
        diff = get_diff(source, target, ignore)

        if not diff:
            self._log("Sin diferencias. Nada que sincronizar.", "OK")
            self._set_status("Sin cambios.")
            self._set_buttons_enabled(True)
            return

        self._log(f"Copiando {len(diff)} archivo(s)...", "INFO")
        for rel_path, status in diff:
            src_file = os.path.join(source, rel_path)
            dst_file = os.path.join(target, rel_path)
            try:
                os.makedirs(os.path.dirname(dst_file), exist_ok=True)
                shutil.copy2(src_file, dst_file)
                self._log(f"  [{status}] {rel_path}", status)
            except Exception as e:
                self._log(f"  ERROR copiando {rel_path}: {e}", "ERROR")

        mod_count = sum(1 for _, s in diff if s == "MOD")
        new_count = sum(1 for _, s in diff if s == "NEW")

        self._set_status("Configurando identidad Git...")
        self._git(target, ["config", "user.name",  git_user])
        self._git(target, ["config", "user.email", git_email])

        original_url = get_remote_url(target, remote_name)
        if not original_url:
            self._log(
                f"ERROR: no se pudo obtener la URL del remote '{remote_name}'.", "ERROR"
            )
            self._set_buttons_enabled(True)
            return

        url_with_creds = build_remote_url_with_creds(original_url, git_user, git_password)
        url_safe       = build_remote_url_with_creds(original_url, git_user, "***")
        self._log(f"Remote URL: {url_safe}", "INFO")

        ok = self._git(target, ["remote", "set-url", remote_name, url_with_creds],
                       password=git_password)
        if not ok:
            self._set_buttons_enabled(True)
            return

        success = False
        try:
            self._set_status("Ejecutando git add...")
            if not self._git(target, ["add", "."]):
                return

            timestamp  = datetime.now().strftime("%d/%m/%Y %H:%M")
            commit_msg = f"pase a cliente dev - {timestamp}"
            self._set_status("Creando commit...")
            if not self._git(target, ["commit", "-m", commit_msg]):
                return

            self._set_status(f"Haciendo push a {remote_name}/{branch}...")
            if has_upstream(target, branch):
                push_args = ["push", remote_name, branch]
            else:
                self._log("Rama sin upstream. Usando --set-upstream...", "INFO")
                push_args = ["push", "--set-upstream", remote_name, branch]

            if not self._git(target, push_args, password=git_password, timeout=90):
                return

            success = True

        finally:
            subprocess.run(
                ["git", "-C", target, "remote", "set-url", remote_name, original_url],
                capture_output=True,
            )
            self._log("Credenciales eliminadas del remote.", "INFO")

        if not success:
            self._set_buttons_enabled(True)
            return

        hora = datetime.now().strftime("%H:%M:%S")
        self._log("", "INFO")
        self._log("=== Sincronizacion completada ===", "OK")
        self._log(f"  Archivos [MOD]: {mod_count}", "MOD")
        self._log(f"  Archivos [NEW]: {new_count}", "NEW")
        self._log(f"  Rama: {branch}", "INFO")
        self._log(f"  Usuario: {git_user}", "INFO")
        self._log(f"  Hora: {hora}", "INFO")
        self._set_status(f"Listo. {mod_count} mod, {new_count} nuevos - {hora}")
        self._set_buttons_enabled(True)

    def _git(self, cwd: str, args: list, silent_on_error: bool = False,
             password: str = "", timeout: int = 30) -> bool:
        cmd = ["git", "-C", cwd] + args
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", timeout=timeout
            )
        except subprocess.TimeoutExpired:
            self._log(f"ERROR: timeout ejecutando git {' '.join(args[:2])}", "ERROR")
            return False
        if result.returncode != 0:
            if not silent_on_error:
                verb   = " ".join(args[:2])
                stderr = sanitize_output(result.stderr.strip(), password)
                self._log(f"ERROR git {verb}: {stderr}", "ERROR")
            return False
        return True

    def _on_close(self):
        save_config(self._collect_config())
        self.destroy()


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

def main():
    app = SarenSyncApp()
    app.mainloop()


if __name__ == "__main__":
    main()