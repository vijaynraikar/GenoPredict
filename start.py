import os
import sys
import subprocess
import time

# Reconfigure stdout/stderr for UTF-8 output on Windows terminals if supported
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

def main():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Determine python executable (prefer venv if present)
    venv_py_win = os.path.join(root_dir, "venv", "Scripts", "python.exe")
    venv_py_posix = os.path.join(root_dir, "venv", "bin", "python")
    
    if os.name == "nt" and os.path.exists(venv_py_win):
        python_exe = venv_py_win
    elif os.path.exists(venv_py_posix):
        python_exe = venv_py_posix
    else:
        python_exe = sys.executable

    print("\n" + "=" * 55)
    print(" [GenomeAI] Starting GenomeAI Enterprise LIS")
    print("=" * 55)
    print(f" [1/2] Launching Backend (uvicorn backend.main:app)...")
    
    # Start Backend
    backend_cmd = [python_exe, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"]
    backend_proc = subprocess.Popen(backend_cmd, cwd=root_dir)

    print(" [2/2] Launching Frontend (npm run dev)...")
    frontend_dir = os.path.join(root_dir, "frontend")
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    frontend_proc = subprocess.Popen([npm_cmd, "run", "dev"], cwd=frontend_dir)

    print("\n" + "=" * 55)
    print(" [OK] GenomeAI LIS Started Successfully!")
    print("=" * 55)
    print(" Frontend URL : http://localhost:5173")
    print(" Backend API  : http://127.0.0.1:8000")
    print(" API Docs     : http://127.0.0.1:8000/docs")
    print(" Press Ctrl+C to stop all services.\n")

    try:
        while True:
            time.sleep(1)
            if backend_proc.poll() is not None:
                print("[!] Backend process stopped.")
                break
            if frontend_proc.poll() is not None:
                print("[!] Frontend process stopped.")
                break
    except KeyboardInterrupt:
        print("\n[!] Shutting down GenomeAI services...")
    finally:
        for proc in (backend_proc, frontend_proc):
            if proc and proc.poll() is None:
                try:
                    if os.name == "nt":
                        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    else:
                        proc.terminate()
                except Exception:
                    pass
        print(" [OK] All services stopped successfully.")

if __name__ == "__main__":
    main()
