# Rabbit's Windows 7 Universal Revival Patcher

Keep your Windows 7 PC alive, safe, and able to run modern programs — without switching to Windows 10 or 11.

Everything is packed into **one simple program**: **`RabbitsWin7UniversalRevivalPatcher.exe`**.
No messy folders, no registry editing by hand, no ads, and no tracking.

---

## Which Windows 7 PCs Does This Work On?
It works on **all editions of Windows 7** (32-bit and 64-bit):
- Windows 7 Starter, Home Basic, Home Premium, Professional, Enterprise, and Ultimate
- Windows 7 N and KN editions
- Both original Windows 7 and Service Pack 1 (SP1)

---

## How to Install and Run (2 Easy Steps)

1. Download **`RabbitsWin7UniversalRevivalPatcher.exe`** to your Windows 7 computer.
2. **Double-click** `RabbitsWin7UniversalRevivalPatcher.exe` (click **Yes** when Windows asks for Administrator permission so it can check and repair system files).
3. Follow the simple 2-step welcome screen:
   - **Step 1 — Create Safety Backup:** Click **Step 1: Create Safety Backup Now**. This saves a Windows Restore Point so you can always undo changes later if you ever want to.
   - **Step 2 — Install & Open Patcher:** Click **Step 2: Install to My PC & Open Patcher**. This installs the program cleanly onto your PC, puts **Rabbit's Win7 Revival Patcher** on your Desktop and Start Menu, adds a handy right-click tool, and opens the main patcher automatically.

---

## How to Use Every Part of the App

### Tab 1 — Windows 7 Updater (Start Here!)
Works just like the classic Windows 7 Updater:
- Automatically scans **14 key parts** of your Windows 7 system (Service Pack 1, SHA-2 installer trust, modern app loader, Visual C++ libraries, .NET 4.8, DirectX, secure HTTPS internet settings, security certificates, and VxKex).
- Shows a clear banner at the top (**Green** = Up to date, **Amber** = Recommended updates ready, **Red** = Important fixes needed).
- Review the plain-English checklist on the right and click **Install All Needed Fixes**.
- It always asks for your confirmation before changing anything, and you can watch every step happen live in the **Activity Feed** at the bottom.
- **Auto-Install Downloaded Updates:** When a Microsoft Update Catalog page opens in your browser, click Download for your Windows 7 version. As soon as the `.msu` download finishes, Rabbit's Patcher detects it and asks if you want to install it automatically.

### Tab 2 — Fix a Broken Program
Have an app or game installer that crashes or refuses to open on Windows 7?
- Click **Choose File...** and pick the `.exe` (or right-click any `.exe` on your PC and choose **Send to -> Fix with Rabbit's Win7 Patcher**).
- Click **Deep Scan File** to find missing files, 32-bit/64-bit mismatches (`0xc000007b`), or Windows 10 version locks.
- Follow the plain-English step-by-step fix shown underneath, or use the 1-click buttons:
  - **Make App Think It's Win10 (Add to VxKex)**
  - **Unlock 'Requires Win10' Lock** (automatically saves a `.win7bak` backup first)
  - **Inject Missing Stub DLL** (safely drops our built-in Windows 7 compatibility file beside the app after you confirm)

### Tab 3 — Look Up an Error
Got a confusing error popup?
- Type or paste the error code (like `0xc000007b`, `The parameter is incorrect`, or `VCRUNTIME140.dll`) and click **Find Plain-English Fix** for numbered instructions and official Microsoft links.

### Tab 4 — Windows 10/11 App Mode (VxKex & Background Services)
- **Run Stubborn Installer (Win10 Mode):** Pick any setup `.exe` that complains *"Requires Windows 10 or later"* — it automatically applies Windows 10 compatibility mode and starts the installer.
- **+ Add App (.exe):** Add any installed program so it runs in Windows 10 or 11 mode.
- **Fix Self-Updating App Folder:** If an app stops opening after updating itself, point this at its folder to re-enable compatibility automatically.
- **Background Services Helper:** Inspect third-party background services and turn on Windows 10 mode if a service fails to start.

### Tab 5 — Modern Internet Bridge
- Click **Turn ON Modern Internet Bridge** if an older Windows 7 app cannot connect to modern HTTPS (TLS 1.3) websites.

### Tab 6 — Essential Win7 Apps
- 1-click official downloads (with automatic setup launch) for **Legacy Update**, **VxKex**, **Visual C++ All-in-One**, **.NET 4.8**, **DirectX June 2010**, **Supermium** (modern Chrome for Win7), and **r3dfox** (modern Firefox for Win7).

---

## Frequently Asked Questions

**Is it safe? What if I want to undo something?**
Every registry change, file unlock, and download asks for your confirmation first. Step 1 creates a Windows Restore Point so you can always open **Start -> System Restore** and roll your PC back to the exact state it was in before patching.

**Why does Windows ask for Administrator permission?**
Installing Microsoft updates, updating security certificates, and configuring Windows 7 compatibility settings require Administrator access.

**Want to see technical details (KB numbers, registry paths, C++ stubs)?**
Check **Pro Mode** in the top-right corner at any time.