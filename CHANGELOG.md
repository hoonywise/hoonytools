# Changelog

All notable changes to **HoonyTools** will be documented in this file.

---

## v2.3.0 — Saved Passwords in the Credential Store (2026-12-22)

### Changed

- **Saved passwords are in the credential store of your system** (Credential Manager on Windows, Keychain on macOS, Secret Service on Linux) instead of `libs/config.ini`. The login popup and Settings look the same. The file keeps the username, the DSN and a note that the password is saved
- **Passwords that are still in `libs/config.ini` are moved at the first start.** Each one is read back from the store before it is taken out of the file. If a step fails, the file stays as it is and the login works as before. The log pane shows what happened. People who share one HoonyTools folder are asked for the password once
- **New requirement:** `keyring`. Run `pip install -r requirements.txt` after the update. Without it HoonyTools works, but cannot save passwords. The EXE includes it, and the build fails if it does not
- **Settings:** OK and Apply only change a login if you changed its fields, and no longer reload the object panes from the Appearance tab. If a saved password cannot be read, its field is empty and OK keeps it

### Fixed

- **`libs/config.ini` is replaced in one step when a login is saved**, so a full disk cannot leave it empty
- **Passwords with a `%` can be saved**, and passwords with an accent are read correctly on Windows
- **A line of a broken `libs/config.ini` no longer appears in the log**
- **Local settings files in the EXE build**: `build_pkg.py` bundled the `libs` folder as it was on the build machine, including `libs/config.ini` if there was one. The EXE and the source ZIP are now both made from a cleaned copy without `.ini`, `.env` and `.log` files or local JSON settings, and the build stops and removes the EXE if it still finds one inside

---

## v2.2.4 — Fix Squished macOS Buttons (2026-02-27)

`tkmacosx.Button` interprets `width` and `height` as **pixels**, while `tk.Button` interprets them as **character/line units**. This caused all macOS buttons with explicit `width` (e.g. `width=10`) to render at ~10 pixels wide instead of ~126 pixels — appearing squished or near-invisible.

### Fixed

- **Squished buttons on macOS**: Wrapped `tkmacosx.Button` in `libs/compat.py` with a subclass that automatically converts character-unit `width`/`height` to pixel values using font measurement (`font.measure("0")` for width, `font.metrics("linespace")` for height)
- **Tight button padding**: `tkmacosx.Button` defaults to `padx=1, pady=1`, making buttons look cramped vs native `tk.Button`. The wrapper now defaults to `padx=7, pady=3` to match the standard button appearance

### Technical Details

- Conversion formula: `width_px = char_count * font.measure("0") + 2 * padx`
- Height formula: `height_px = line_count * font.metrics("linespace") + 2 * pady`
- Buttons without explicit `width`/`height` are left untouched (tkmacosx auto-sizes correctly)
- Custom font specs are resolved for accurate measurement; falls back to `TkDefaultFont`

### Files Modified

| File | Changes |
|------|---------|
| `libs/compat.py` | Replaced direct `tkmacosx.Button` re-export with `Button` subclass that converts character units to pixels |

No changes to any consumer files — all 10+ files already import via `from libs.compat import Button`, and the subclass preserves `isinstance()` compatibility.

---

## v2.2.3 — macOS Button Theming via tkmacosx (2026-02-24)

On macOS, the native Aqua/Cocoa backend causes `tkinter.Button` to completely ignore `bg`, `fg`, `activebackground`, and `activeforeground` configuration. All buttons render as white/native gray regardless of the selected theme.

This release introduces `libs/compat.py`, a cross-platform Button wrapper that uses `tkmacosx.Button` (a Canvas-based drop-in replacement) on macOS and the standard `tkinter.Button` on Windows/Linux. All 96 Button instances across 10 source files now use the compat wrapper. The theme walker in `gui_utils.py` was updated to detect `tkmacosx.Button` (which reports `winfo_class() == 'Canvas'`) via `isinstance()` check.

### Added

- **`libs/compat.py`**: New cross-platform Button compatibility module. Exports `Button` class -- `tkmacosx.Button` on macOS (with fallback to `tk.Button` if not installed), `tk.Button` on Windows/Linux
- **`tkmacosx` dependency**: Added `tkmacosx; sys_platform == 'darwin'` to `requirements.txt`

### Changed

- **96 Button instances updated across 10 files**: All `tk.Button(` and bare `Button(` (from tkinter) calls now use `from libs.compat import Button`
- **Theme walker** (`libs/gui_utils.py`): `apply_theme_to_existing_widgets()` now detects `tkmacosx.Button` widgets (which report as `'Canvas'` via `winfo_class()`) and routes them to `apply_theme_to_button()` instead of the generic Canvas handler

### Files Modified

| File | Changes |
|------|---------|
| `libs/compat.py` | **NEW** -- Cross-platform Button wrapper |
| `requirements.txt` | Added `tkmacosx; sys_platform == 'darwin'` |
| `libs/gui_utils.py` | Import `_CompatButton`, `isinstance()` check in Canvas branch of theme walker |
| `HoonyTools.pyw` | `from libs.compat import Button`, replaced 11x `tk.Button(` |
| `libs/settings.py` | `from libs.compat import Button`, replaced 8x `tk.Button(` |
| `libs/oracle_db_connector.py` | `from libs.compat import Button`, replaced 2x `tk.Button(` |
| `tools/mv_refresh_gui.py` | `from libs.compat import Button`, replaced 11x `tk.Button(` |
| `loaders/sql_view_loader.py` | `from libs.compat import Button`, replaced 3x `tk.Button(` |
| `loaders/sql_mv_loader.py` | `from libs.compat import Button`, replaced 11x `tk.Button(` |
| `tools/pk_designate_gui.py` | Moved `Button` import from tkinter to `libs.compat` (9 instances) |
| `tools/index_gui.py` | Moved `Button` import from tkinter to `libs.compat` (4 instances) |
| `loaders/excel_csv_loader.py` | Moved `Button` import from tkinter to `libs.compat` (27 instances, 4 import sites) |
| `tools/object_cleanup_gui.py` | Mixed: moved `Button` import + replaced 5x `tk.Button(` (10 total) |

### Platform Compatibility Update

| Feature | Windows | macOS | Linux |
|---------|---------|-------|-------|
| Button theming (bg/fg colors) | Full | Full (via `tkmacosx`) | Full |

---

## v2.2.2 — Cross-Platform Compatibility: macOS & Linux Support (2026-02-23)

This release removes all Windows-specific dependencies from the runtime code path, making HoonyTools compatible with macOS and Linux in addition to Windows. The GUI, theme system, icon handling, splash screen, system tray, and build pipeline are all now cross-platform.

### Fixed (Critical — Previously crashed on macOS/Linux)

- **`pywin32` blocked installation**: `pip install -r requirements.txt` failed on macOS/Linux because `pywin32` is Windows-only. Now conditional: `pywin32; sys_platform == 'win32'`
- **Unguarded `iconbitmap(.ico)` crashed on startup**: `root.iconbitmap(default=...)` at main window creation was not inside a try/except or platform check. macOS tkinter does not support `.ico` format here → `TclError` crash. Now guarded with `sys.platform.startswith("win")`
- **`ctypes.wintypes` import crashed color picker**: `from ctypes import wintypes` was outside the try/except block in `ask_color_with_persistence()`. On macOS/Linux, `ctypes.wintypes` does not exist → `ImportError` when opening the color customizer. Moved inside the existing try/except block
- **Windows system colors incompatible**: The `system_light` theme used Windows-only tkinter color names (`SystemButtonFace`, `SystemWindow`, `SystemHighlight`, etc.) that are not recognized on macOS/Linux. Replaced all 28 color values with cross-platform hex equivalents

### Fixed (Moderate — Feature loss or degraded behavior)

- **`pystray` import failure**: Top-level `import pystray` would crash if the platform backend was missing. Now wrapped in try/except with `HAS_PYSTRAY` flag; tray icon setup is skipped gracefully when unavailable
- **Splash screen transparency**: `splash.attributes('-alpha', ...)` can fail on some Linux window managers (e.g., Wayland compositors). Added `_splash_alpha_supported` detection; fade-in/fade-out animation is skipped gracefully on unsupported platforms (splash displays at full opacity)
- **Dialog windows had no icon on macOS/Linux**: All 6 dialog files used `iconbitmap(.ico)` which silently failed on non-Windows. Added `iconphoto(.png)` cross-platform fallback using `hoonywise_300.png` so dialog windows display the app icon on all platforms
- **Tooltip `wm_overrideredirect` on Wayland**: Override-redirect windows can fail on Linux Wayland sessions. Wrapped in try/except for robustness

### Added

- **macOS pystray dependencies**: Added `pyobjc-core` and `pyobjc-framework-Cocoa` as macOS-conditional dependencies in `requirements.txt` for system tray icon support
- **`build_exe.sh`**: New macOS/Linux build script — shell equivalent of `build_exe.bat` with `:` separator for PyInstaller `--add-data`, `pkill` instead of `taskkill`, `.icns` icon detection on macOS, and Unix-compatible paths

### Changed

- **`system_light` theme**: All 28 color keys now use portable hex values instead of Windows system color names. Visual appearance is virtually identical to the previous Windows-native look
- **`LIGHT_BG` legacy constant**: Changed from `'SystemButtonFace'` to `'#f0f0f0'`
- **Settings dialog**: Replaced 8 hardcoded `bg='SystemButtonFace'` references with `bg='#f0f0f0'`
- **Color picker docstring**: Updated to document cross-platform behavior (Windows native API with tkinter fallback on macOS/Linux)
- **Semantic color skip-list**: Removed `'systemwindowtext'` and `'systembuttontext'` from `apply_theme_to_existing_widgets()` since those values no longer appear in themes

### Files Modified

| File | Changes |
|------|---------|
| `requirements.txt` | `pywin32` conditional, added `pyobjc-core` + `pyobjc-framework-Cocoa` for macOS |
| `HoonyTools.pyw` | Guarded `iconbitmap`, guarded `pystray` import with `HAS_PYSTRAY`, splash `-alpha` detection, tray setup guard |
| `libs/gui_utils.py` | Replaced `system_light` theme colors, updated `LIGHT_BG`, moved `wintypes` import, updated docstring, cleaned semantic skip-list |
| `libs/settings.py` | Replaced 8x `SystemButtonFace`, added `iconphoto` fallback (2 locations), split icon try/except blocks |
| `libs/oracle_db_connector.py` | Added `iconphoto(.png)` cross-platform fallback for login dialog |
| `loaders/sql_view_loader.py` | Added `iconphoto(.png)` fallback, split icon try/except blocks |
| `loaders/sql_mv_loader.py` | Added `iconphoto(.png)` fallback, split icon try/except blocks |
| `tools/mv_refresh_gui.py` | Added `iconphoto(.png)` fallback, split icon try/except blocks |
| `tools/pk_designate_gui.py` | Guarded tooltip `wm_overrideredirect` with try/except |
| `build_exe.sh` | **NEW** — macOS/Linux PyInstaller build script |

### Platform Compatibility

| Feature | Windows | macOS | Linux |
|---------|---------|-------|-------|
| GUI & all tools | Full | Full | Full |
| Theme system (16 presets + custom) | Full | Full | Full |
| Window icons | `.ico` taskbar + `.png` title bar | `.png` only | `.png` only |
| System tray icon | Full | Requires `pyobjc` | Requires `python3-xlib` or AppIndicator |
| Color picker custom swatches | 16-slot persistence via Windows API | Basic tkinter picker (no persistence) | Basic tkinter picker (no persistence) |
| Splash fade animation | Full | Full | May skip on Wayland |
| Multi-monitor DPI centering | Full (Win32 API) | Primary monitor only | Primary monitor only |
| Build script | `build_exe.bat` | `build_exe.sh` | `build_exe.sh` |

---

## v2.2.1 — Deep Code Review: 26 Bug Fixes Across All Tools (2026-02-22)

This release delivers two rounds of comprehensive code review targeting cross-tool interaction bugs, data integrity issues, resource leaks, and UI reliability problems. All changes are minimal, targeted fixes verified with syntax checks.

### Fixed (Round 1 — Initial Review & Cleanup)

- **Bible Books duplicate key**: Fixed duplicate `"jn"` key in `bible_books.py` — John now uses `"jo"` to match `en_kjv.json`
- **SQL spacing bug**: Fixed missing spaces in f-string SQL in `pk_designate_gui.py`
- **Wrong config key**: Fixed `'username'` → `'user'` dict key mismatch in `HoonyTools.pyw` (2 locations)
- **Incomplete dark theme detection**: Added 7 missing dark themes to `is_dark_theme()` in `gui_utils.py`
- **Broken getattr(globals())**: Fixed invalid `getattr(globals(), ...)` pattern in `abort_manager.py`
- **Thread safety**: Added `threading.Lock` for `created_tables` set in `abort_manager.py`
- **Destroy binding overwrite**: Fixed `<Destroy>` binding overwrite in `excel_csv_loader.py` with `add='+'`
- **MouseWheel leak**: Added `unbind_all("<MouseWheel>")` in destroy handlers (2 locations)
- **Dead code removal**: Removed dead `eval`/`dir` code block and unused `_all_buttons` list
- **Bare except clauses**: Fixed bare `except:` → `except Exception:` (2 locations)
- **Unused imports**: Removed unused imports across 8 files
- **Dead function**: Removed unused `create_materialized_view_logs` function in `mv_refresh_gui.py`

### Fixed (Post-Review)

- **Wrong-schema operations**: Fixed `stored_credentials` usage → `get_credentials('schema1')` in index and drop launchers
- **Log auto-scroll broken**: Fixed `yview_moveto` locking scroll position → replaced with `vbar.set`

### Fixed (Round 2 — Deep Per-Tool Review)

- **NaN data corruption**: Fixed `df.astype(str).fillna('')` → `df.fillna('').astype(str)` in Excel/CSV loader (4 locations) — prevented NaN from becoming literal `"nan"` strings in Oracle
- **Wrong-schema commit**: Fixed `conn.commit()` → `active_conn.commit()` in MV Manager's `do_create_logs()` — was committing on schema1 connection even when operating on schema2 (4 commit calls)
- **Dead code path (MV log detection)**: Removed `'detect_tables_from_sql' in globals()` and `'detect_existing_mlog' in globals()` checks that always failed because these were locally-scoped imports, not module globals — this silently disabled the entire MV log detection feature
- **Multi-select crash**: Added guard in `do_create_logs()` for multi-selection dict shape (no `'source'` key) — now shows "select single MV" message instead of crashing
- **Wrong-schema diagnostics**: Fixed `show_diag()` to use `active_conn.cursor()` instead of hardcoded `conn.cursor()` (schema1)
- **Connection nuke on close**: Added `schema=` parameter to `session.close_connections()` calls in 4 tool files (7 call sites) — previously closed ALL schema connections when any tool closed
- **Logger name mismatch**: Fixed 6 bare logger names (e.g., `"abort_manager"`) to full module paths (e.g., `"libs.abort_manager"`) and added 7 missing tool module loggers — tool logs now reach the GUI log area
- **Status light stuck red**: Added `on_finish()` callback when connection fails in `sql_view_loader.py` and `sql_mv_loader.py` — status light now resets to idle on cancel
- **Dark theme text invisible**: Replaced hardcoded `fg='#333'` with theme-aware color in PK Designator help text
- **SQL injection safety**: Added double-quoting for `{schema}` and `{column}` identifiers in DELETE statement in `object_cleanup_gui.py`
- **Stale connection refs**: Added `session.unregister_connection()` before closing ephemeral connections in 3 launcher fallback paths
- **Cursor leaks**: Fixed `rc_cur` and `null_cur` not closed on exception in `pk_designate_gui.py` — added `finally` blocks
- **Unique constraint indexes**: Added `'U'` to constraint type filter in `_drop_table_indexes()` so unique constraint indexes aren't dropped directly (which would fail with ORA-02429)
- **CSV BOM handling**: Added `encoding='utf-8-sig'` to `pd.read_csv()` calls in Excel/CSV loader for Windows-exported CSV files
- **MV Manager orphaned window**: Added `parent=` parameter to `run_mv_refresh_gui()` and launcher now passes `parent=root`
- **Duplicate log messages**: Every log message appeared twice because per-module loggers had handlers AND `propagate=True` — removed per-module handlers so messages only flow through the root logger
- **Schema2 refresh asymmetry**: `refresh_schema2_objects()` used raw `oracledb.connect()` bypassing `get_db_connection()` — no "Connected" log message, no session registration. Refactored to mirror schema1's pattern using `get_db_connection(schema='schema2', root=root)`

### Improved

- **Auto-uppercase view/MV names**: View and MV name entry fields in SQL View Loader and SQL MV Loader now auto-uppercase as you type — Oracle stores unquoted identifiers as uppercase, so this prevents accidental case-sensitive object creation
- **Mass drop order of operations**: Reversed drop order from TABLE-first to dependent-objects-first (PK → INDEX → MVIEW LOG → MV → VIEW → TABLE). Dependent objects now drop explicitly before their parent tables, preventing ORA-12083 and constraint violation errors during mass drops
- **Default CASCADE CONSTRAINTS PURGE**: Table drops in mass-drop mode now use `CASCADE CONSTRAINTS PURGE` by default instead of plain `PURGE` — handles FK references from tables outside the drop selection without requiring the "Force Drop" fallback
- **User-friendly connection error messages**: Replaced verbose Python tracebacks in the log pane with clean single-line error messages for 13 specific Oracle/driver error codes (ORA-01017, ORA-12543, ORA-12170, ORA-12541, ORA-12528, ORA-12514, ORA-12154, ORA-01034, ORA-12537/12547, DPY-4026, DPY-4011, DPY-6005). Each error includes actionable guidance in the popup dialog. Full tracebacks are still available at DEBUG level for troubleshooting
- **PK-backing index identification in Index Manager**: PK-backing indexes now display as `PK INDEX` type instead of `UNIQUE`, making them visually distinct from regular indexes. Attempting to drop a PK-backing index shows a friendly message directing the user to drop the PRIMARY KEY constraint from the main object pane instead of failing with ORA-02429

### Files Modified

| File | Changes |
|------|---------|
| `HoonyTools.pyw` | Fixed logger names (13 modules), ephemeral connection cleanup, MV Manager parent parameter, fixed duplicate logging (removed per-module handlers), refactored schema2 refresh to use `get_db_connection()`, removed unused `dwh_prompting` global |
| `tools/mv_refresh_gui.py` | Fixed wrong-schema commit (4 calls), removed dead globals() checks, multi-select guard, show_diag() connection fix, added parent parameter |
| `tools/pk_designate_gui.py` | Theme-aware help text color, cursor leak fixes (2 locations), scoped close_connections |
| `tools/index_gui.py` | Scoped close_connections to schema_key, PK-backing index detection (`PK INDEX` type label), blocked drop with friendly message, clean error logging |
| `tools/object_cleanup_gui.py` | SQL identifier quoting, unique constraint filter, scoped close_connections, revised mass-drop order (dependent objects first), default CASCADE CONSTRAINTS PURGE |
| `loaders/excel_csv_loader.py` | NaN fix (4 locations), CSV encoding, scoped close_connections (3 locations) |
| `loaders/sql_view_loader.py` | on_finish callback on connection failure, auto-uppercase view name entry |
| `loaders/sql_mv_loader.py` | on_finish callback on connection failure, auto-uppercase MV name entry |
| `libs/abort_manager.py` | Thread-safe created_tables, fixed getattr pattern |
| `libs/bible_books.py` | Fixed duplicate key |
| `libs/gui_utils.py` | Expanded is_dark_theme() coverage |
| `libs/oracle_db_connector.py` | Removed unused imports, user-friendly connection error messages (13 specific ORA/DPY handlers) |

---

## v2.2.0 — Comprehensive Dialog Theming & Splash Screen Controls (2026-02-21)

This release implements comprehensive theme support across all tool dialogs, adds splash screen controls, and fixes several theming and settings-related bugs.

### Added

- **Comprehensive Dialog Theming**: All tool dialogs now support full theme system with live updates:
  - `apply_theme_to_dialog(win)` - Apply theme immediately after creating a Toplevel dialog
  - `apply_theme_to_existing_widgets(win)` - Update all widgets when theme changes live
  - Widgets created after `apply_theme_to_dialog()` automatically inherit theme colors via Tk option database
  - Semantic colors (red/green status labels) are automatically preserved during theme updates

- **Splash Screen Settings** (Settings → Appearance):
  - "Show splash screen on startup" checkbox - disable to skip splash and launch GUI immediately
  - Opacity slider (0-100%) - control maximum opacity of splash screen
  - Settings persist in `config.ini` under `[Appearance]` section
  - Opacity slider is grayed out when splash is disabled (visual feedback)

- **Entry Widget Disabled State Theming**: Added `disabledBackground` and `disabledForeground` support in `configure_root_options()` and `apply_theme_to_entry()` for proper theming of disabled Entry widgets (e.g., threshold field in PK Designator)

### Changed

- **Theme Callback System**: All tool dialogs now use `gui_utils.register_theme_callback()` for live theme updates instead of polling or parent-based callbacks

- **Settings Cancel Button**: Now properly restores original values when Cancel is pressed:
  - Restores theme preset to original selection
  - Restores splash screen enabled state
  - Restores splash opacity value
  - Fixes bug where category switching cleared original values (preserved in `entry_refs`)

- **Splash Screen Fade-In Bug Fixed**: Splash screen now reaches full target opacity instead of stopping at 95% due to floating-point comparison issue

### Removed

- **Debug Button in MV Loader**: Removed "Show debug info" button from Existing MV Log dialog (was a development remnant)

- **Old Theming Code**: Removed from all tool dialogs:
  - `_detect_dark_from_style()` functions
  - `_apply_dark_mode_to_buttons()` functions
  - `_apply_entry_theme()` functions
  - `_all_buttons` lists and manual button styling
  - Polling-based theme detection (`_poll_theme()`)

### Files Modified

| File | Changes |
|------|---------|
| `libs/gui_utils.py` | Added Entry disabled state options, fixed `insertbackground` color |
| `libs/settings.py` | Added Splash Screen settings (checkbox + opacity slider), Cancel restoration logic, preserved original values across category switches |
| `HoonyTools.pyw` | Splash screen reads `splash_enabled` and `splash_opacity` from config, fixed fade-in to reach target opacity |
| `loaders/sql_mv_loader.py` | Full dialog theming, removed debug button and diagnostic code |
| `loaders/sql_view_loader.py` | Full dialog theming with live updates |
| `loaders/excel_csv_loader.py` | Full dialog theming for 8 dialogs |
| `tools/mv_refresh_gui.py` | Full dialog theming with live updates |
| `tools/pk_designate_gui.py` | Full dialog theming, fixed threshold Entry theming |
| `tools/index_gui.py` | Full dialog theming with live updates |
| `tools/object_cleanup_gui.py` | Full dialog theming for 4 dialogs |

### Default Settings (Fresh Install)

| Setting | Default Value |
|---------|---------------|
| Splash Screen | Enabled |
| Splash Opacity | 100% |
| Theme | System Light |

---

## v2.1.8 — Theme System with Full Chrome Theming & Custom Colors (2026-02-21)

This release introduces a comprehensive theme system with 7 preset themes, **full chrome theming**, and **custom color support**. The entire UI (buttons, labels, frames, menus, borders) can now be themed. Users can customize any of the 22 color keys via the new Customize Colors dialog.

### Added

- **Theme System Infrastructure** (`libs/gui_utils.py`):
  - 7 preset themes + Custom: Pure Black, Midnight, Charcoal, Slate, Graphite, Silver, System Light, Custom
  - **22 color keys** for full UI customization:
    - Content panes: `pane_bg`, `pane_fg`, `select_bg`, `insert_bg`
    - Window chrome: `window_bg`, `border_bg`
    - Labels: `label_bg`, `label_fg`
    - LabelFrames: `labelframe_bg`, `labelframe_fg`
    - Buttons: `button_bg`, `button_fg`, `button_active_bg`, `button_active_fg`
    - Entry fields: `entry_bg`, `entry_fg`
    - Menus: `menu_bg`, `menu_fg`, `menu_active_bg`, `menu_active_fg`
    - Checkboxes: `checkbox_bg`, `checkbox_fg`, `checkbox_select`
    - Scrollbars: `scrollbar_bg`, `scrollbar_fg`
  - Per-widget styling functions: `apply_theme_to_pane()`, `apply_theme_to_window()`, `apply_theme_to_button()`, `apply_theme_to_label()`, `apply_theme_to_entry()`, `apply_theme_to_menu()`, `apply_theme_to_checkbox()`, `apply_theme_to_scrollbar()`, `apply_theme_to_widget()`
  - TTK style configuration: `configure_ttk_styles()`
  - Root option database configuration: `configure_root_options()`
  - Callback registration for live theme updates across all windows
  - Automatic migration from legacy `dark_mode` setting to new `theme.preset`
  - Custom color persistence: `load_custom_colors_from_config()`, `save_custom_color_to_config()`, `save_all_custom_colors()`

- **Customize Colors Dialog** (`libs/settings.py`):
  - New `CustomizeColorsDialog` class for editing all 22 color keys
  - Scrollable interface with colors grouped by category (Content Panes, Window Chrome, Buttons, etc.)
  - Clickable color swatches that open the system color picker
  - Live preview via "Apply" button
  - "Reset to Preset" option to discard customizations
  - Custom colors stored in `config.ini` with `custom_` prefix (e.g., `custom_pane_bg`)

- **Theme Dropdown in Settings**: New "Themes" section in Appearance panel with:
  - Dropdown to select preset theme (Pure Black to System Light, plus Custom)
  - Live preview - changes apply immediately when selecting
  - "Customize..." button opens the Customize Colors dialog

- **Unified `apply_full_theme()` function**: Replaces separate `set_panes_dark()`/`set_panes_light()` functions with a single function that reads all colors from the theme system

### Changed

- **Full Chrome Theming**: All preset themes now apply colors to the **entire UI**, including:
  - Window backgrounds
  - All buttons (verse navigation, schema pane buttons)
  - Menu bar and menu items
  - Labels and LabelFrames
  - Entry fields
  - Scrollbars
  - Borders and separators

- **Config Structure**: Theme is now stored in `[theme]` section with `preset` key. Legacy `[preferences]` → `dark_mode` is auto-migrated and removed.

- **System Light uses Windows system colors**: The System Light theme uses Windows system color names (e.g., `SystemButtonFace`, `SystemButtonText`) to respect user's Windows theme and high contrast settings

### Removed

- **View Menu**: Removed entirely from menu bar. Theme selection is now in Settings > Appearance.

- **Dark Mode Checkbox**: Replaced by Theme dropdown in Settings. "Dark Mode" is now the "Pure Black" preset theme.

- **Separate dark/light theme functions**: Replaced `apply_current_theme()` + `_restore_light_theme()` with unified `apply_full_theme()`

### Files Modified

| File | Changes |
|------|---------|
| `libs/gui_utils.py` | Complete rewrite: 22 color keys, 7 fully-defined presets, per-widget styling functions, TTK style configuration |
| `libs/settings.py` | Theme dropdown, full chrome theming for Settings dialog, registered with gui_utils callbacks |
| `HoonyTools.pyw` | Removed View menu, new unified `apply_full_theme()`, full chrome theming |
| `loaders/sql_mv_loader.py` | Full chrome theming for MV Builder dialog |
| `tools/mv_refresh_gui.py` | Updated to use `gui_utils` theme API |

---

## v2.1.7 — Settings Bug Fix & Logging Cleanup (2026-02-21)

This patch release fixes a critical bug where toggling dark mode in Settings would clear saved credentials, causing login popups to appear for all tools.

### Fixed

- **Settings Credentials Bug**: Fixed bug where clicking OK/Apply in Settings after switching to the Appearance tab (e.g., toggling dark mode) would clear in-memory credentials, causing login popups to appear for all tools. The fix preserves existing config.ini credential values when entry widgets don't exist (i.e., when on a different Settings tab).

### Changed

- **Cleaner Error Logging**: Changed `logger.exception()` to `logger.error()` in MV Loader to show concise ORA error messages without verbose Python tracebacks in the log pane.

### Removed

- **Debug Trace File**: Removed `mv_debug_trace.txt` file generation that was used during development troubleshooting. Errors are still logged via the standard logger.

- **Theme Debug File**: Removed `theme_debug.log` file generation and related `_debug_panes()` function from main GUI.

### Files Modified

| File | Changes |
|------|---------|
| `libs/settings.py` | Fixed credential clearing bug when saving from non-Connections tab |
| `loaders/sql_mv_loader.py` | Removed debug trace file writes, changed 4x `logger.exception()` to `logger.error()` |
| `HoonyTools.pyw` | Removed theme debug logging and `_debug_panes()` function |

---

## v2.1.6 — Dual Schema Clean-Up & Dark Mode Improvements (2026-02-21)

This release removes all hardcoded schema references (previously 'DWH' and 'User') and introduces clean dual schema support with consistent "Schema 1" / "Schema 2" terminology. Also adds dark mode support to additional dialogs.

### Changed

- **Schema Terminology**: Updated all UI labels from "User Schema" / "DWH Schema" to "Schema 1" / "Schema 2" across all tools and loaders.

- **Dynamic Schema Detection**: Schema2 object pane and all tools now use `conn.username.upper()` to detect the actual schema owner instead of hardcoded values.

- **Internal Identifiers**: Parameter values `schema_choice='user'` and `schema_choice='dwh'` remain as internal identifiers that map to Schema 1 / Schema 2 respectively.

### Added

- **Shared Dark Mode Helpers** (`libs/gui_utils.py`): New centralized module with:
  - `is_dark_mode_active()` — Detection function using ttk Style lookup
  - `apply_dark_mode_to_widget()` — Per-widget styling helper
  - `style_dialog_for_dark_mode()` — Batch styling for dialog widgets
  - Color constants: `DARK_BG`, `DARK_FG`, `DARK_BTN_BG`, `DARK_BTN_ACTIVE_BG`, `DARK_INSERT_BG`

- **Dark Mode for "Existing MV Log" Dialog**: Full dark mode support in both `sql_mv_loader.py` and `mv_refresh_gui.py` for the Existing MV Log dialog, including:
  - Dialog background
  - All labels and frames
  - ScrolledText widgets (deps list, DDL preview)
  - Buttons and checkboxes

### Fixed

- **Schema2 Object Pane Bug**: Fixed `refresh_schema2_objects()` which had hardcoded `["DWH"]` in SQL queries instead of using `conn.username.upper()`.

- **MView Manager Login Prompt**: Fixed login prompt appearing even after credentials were saved in Settings by moving the session import to module level in `settings.py`.

### Removed

- **Obsolete File**: Deleted `libs/setup_config.py` (CLI setup script replaced by GUI settings).

- **Hardcoded References**: Removed all hardcoded 'DWH' and 'User' references from:
  - `HoonyTools.pyw` — Schema2 queries, index tool launch, drop handler
  - `tools/mv_refresh_gui.py` — Owner fallbacks, UI messages
  - `tools/index_gui.py` — Legacy backwards-compat code
  - `tools/pk_designate_gui.py` — Owner assignment
  - `tools/object_cleanup_gui.py` — Schema assignment, SQL statements
  - `loaders/excel_csv_loader.py` — Schema assignment, UI labels
  - `loaders/sql_view_loader.py`, `sql_mv_loader.py` — Comments
  - `libs/abort_manager.py` — Comments and variable names

### Files Modified

| File | Changes |
|------|---------|
| `HoonyTools.pyw` | Fixed schema2 queries to use conn.username.upper(), updated UI messages |
| `tools/mv_refresh_gui.py` | Removed 'DWH' fallbacks, updated UI labels, added dark mode to compact dialog |
| `tools/index_gui.py` | Removed legacy backwards-compat code, updated function signature |
| `tools/pk_designate_gui.py` | Uses conn.username.upper(), updated button labels |
| `tools/object_cleanup_gui.py` | Uses conn.username.upper(), updated UI labels |
| `loaders/excel_csv_loader.py` | Uses conn.username.upper(), updated UI labels |
| `loaders/sql_view_loader.py` | Updated comment |
| `loaders/sql_mv_loader.py` | Updated comment, full dark mode for Existing MV Log dialog |
| `libs/abort_manager.py` | Updated comments and variable names |
| `libs/settings.py` | Moved session import to module level |
| `libs/gui_utils.py` | **NEW** — Shared dark mode detection helpers |
| `README.md` | Removed setup_config.py from folder structure |

---

## v2.1.5 — Auto-Refresh, Tool UX Improvements & View Options (2026-02-21)

This release adds automatic object pane refresh on startup and tool close, fixes MV Loader connection handling for consecutive creations, and introduces several UI/UX improvements across the View Loader, MV Loader, and MV Manager.

### Added

- **Auto-Refresh on Startup**: Object panes now automatically refresh when the main GUI launches if saved credentials exist (not on brand new launch without credentials).

- **Refresh on Tool Close**: Both object panes now refresh when any tool GUI is closed (via Close button, X, or Cancel). Applies to:
  - SQL View Loader
  - SQL MV Loader
  - Excel/CSV Loader
  - PK Designator
  - Index Manager
  - MV Manager

- **View Options**: Added two new checkboxes to SQL View Loader:
  - `WITH READ ONLY` — Prevents DML operations through the view
  - `WITH CHECK OPTION` — Ensures INSERTs/UPDATEs satisfy the view's WHERE clause

- **Close Button in MV Manager**: Added a "Close" button at bottom-right with visual spacing from action buttons (`[Create Logs] [Refresh MV]     [Close]`).

- **Import SQL Button**: Added "Import SQL" button to SQL View Loader and SQL MV Loader. Opens file chooser for `.sql` files, loads content into the SQL text pane, and auto-fills the view/MV name from the filename with appropriate prefix (`V_` for views, `MV_` for materialized views). For example, `sales.sql` becomes `V_SALES` or `MV_SALES`.

- **Auto-Refresh on Settings Save**: When credentials are entered/updated via Settings (File → Settings) and saved, object panes now automatically refresh. Dynamic schema labels also update immediately when credentials are set.

### Changed

- **Button Labels**: Changed "Cancel" to "Close" in SQL View Loader and SQL MV Loader for consistency.

- **Button Labels**: Changed "Create View" and "Create Materialized View" to just "Create" with matching width=10.

- **SQL View Loader UI**: Window size, SQL text area, and control layout now match SQL MV Loader for visual consistency:
  - Window geometry: 1300x740
  - SQL text area: width=120, height=25
  - Centered name entry field with width=33

- **SQL MV Loader UI**:
  - Centered "Materialized View Name" label and entry field
  - Centered parameter groups (Build, Refresh Method, Refresh Trigger)
  - Moved "Enable Query Rewrite" checkbox to its own centered row below parameters
  - Entry field width=33 to match View Loader

- **Alignment**: Both View and MV Loader now use a shared container approach to ensure the name entry field aligns symmetrically with the button row below.

### Fixed

- **MV Loader Connection Handling**: Removed `conn.close()` from `on_submit()` finally block. Connection now stays open for consecutive MV creations, matching SQL View Loader behavior.

- **Threading Error on Force Quit**: Wrapped `root.after()` calls in worker threads with `is_gui_running` check to prevent "main thread is not in main loop" RuntimeError when force-quitting during object refresh.

### Files Modified

| File | Changes |
|------|---------|
| `HoonyTools.pyw` | Auto-refresh on startup, `on_finish` callbacks for all tools, threading error fix, exposed refresh callbacks for Settings |
| `loaders/sql_view_loader.py` | UI overhaul (size, layout, centering), "Close" button, "Create" button, WITH READ ONLY/CHECK OPTION, Import SQL button |
| `loaders/sql_mv_loader.py` | Connection fix, UI centering, "Close" button, "Create" button, Query Rewrite on new row, Import SQL button |
| `loaders/excel_csv_loader.py` | Added `on_finish` parameter |
| `tools/pk_designate_gui.py` | Added `on_finish` parameter |
| `tools/mv_refresh_gui.py` | Added "Close" button |
| `libs/session.py` | `set_credentials()` now auto-updates label widgets |
| `libs/settings.py` | Trigger object pane refresh after saving credentials |

---

## v2.1.1 — MV Manager Multi-Select & UX Improvements (2026-02-20)

This patch release enhances the Materialized View Manager with improved multi-select UX, Reset buttons, single-click refresh, and better result display.

### Added

- **Reset Buttons**: Added Reset buttons next to each Refresh button in User and DWH panes. Clicking Reset clears all selections in that pane and clears the right info/sql panes.

- **Multi-Select MV List Display**: When multiple MVs are selected across one or both panes, the bottom-right pane now shows the full list of selected MVs grouped by User/DWH:
  ```
  User MVs:
    - MV_NAME_1
    - MV_NAME_2
  
  DWH MVs:
    - DWH.MV_NAME_3
  ```

- **Session Label Widget Registration**: Schema label widgets (`user_schema_label`, `dwh_schema_label`) are now registered with `session.register_label_widget()`, allowing automatic updates when credentials change elsewhere in the app.

### Changed

- **Single-Click Refresh**: Removed the two-click confirmation mechanism for mass refresh. Clicking "Refresh MV" now immediately proceeds with the refresh operation (User MVs first, then DWH MVs).

- **Refresh Results Display**: After refresh completes:
  - **Top-right pane (info_text)**: Shows brief one-liner summary, e.g., `Refresh complete: 6 succeeded, 0 failed`
  - **Bottom-right pane (sql_text)**: Shows detailed Succeeded/Failed lists with individual MV names

- **Empty Selection Handling**: When no MVs are selected (e.g., after clicking Reset), the right panes are now cleared.

### Fixed

- **Dark Mode Button Styling**: Login dialog buttons now properly apply dark mode styling when the theme is active, using a shared `detect_dark_from_style()` helper.

- **Invalid Character in Splash Screen**: Fixed display issue caused by an invalid/garbled character in the splash screen text.

### Removed

- **`libs/layout_definitions.py`**: Deleted unused 457-line file containing legacy layout constants that were no longer referenced anywhere in the codebase.

### Files Touched

- `tools/mv_refresh_gui.py` — Reset buttons, multi-select display, single-click refresh, result formatting, session registration
- `libs/oracle_db_connector.py` — Dark mode button styling fix
- `HoonyTools.pyw` — Splash screen character fix
- `libs/layout_definitions.py` — **DELETED**

---

## v2.1.0 — Settings Menu GUI (2026-02-20)

This release introduces a comprehensive Settings GUI accessible via the File menu, enabling users to configure application preferences without editing config files directly.

### Added

- **Settings GUI** (`libs/settings.py`): New modal settings dialog with category-based navigation:
  - Left pane: Dark-mode-compatible category list using `ttk.Treeview`
  - Right pane: Scrollable content area with category-specific settings
  - Bottom buttons: OK, Cancel, Apply (OK applies and closes, Cancel discards, Apply saves but keeps window open)
  - Non-invasive status message at bottom showing "Settings saved" in bold blue text, auto-hides after 3 seconds

- **Connections Category**: Configure Schema 1 and Schema 2 database credentials:
  - Username, Password (with "Show password" toggle), and DSN fields for each schema
  - Validation ensures all three fields are filled if any are provided
  - Credentials saved to `config.ini` and loaded into session memory immediately
  - Eliminates login popup if credentials are pre-configured in Settings

- **Appearance Category**: Theme configuration:
  - Dark Mode checkbox that applies immediately without requiring OK/Apply
  - Syncs bidirectionally with View → Dark Mode menu toggle

- **File Menu Updates**:
  - Added "Settings" menu item (launches Settings GUI)
  - Added separator line between tools and exit
  - Added "Exit" menu item (cleanly closes application)

- **Keyboard Shortcut**: `Ctrl+Alt+S` opens Settings dialog (PyCharm-style)

- **Dark Mode Support for Settings**:
  - Category pane follows dark/light theme
  - Connection entry fields (Username, Password, DSN) switch between black/white backgrounds

### Changed

- **Session Memory Integration**: When credentials are saved via Settings, they are immediately loaded into `session.schemas` memory, preventing unnecessary login popups when using tools.

- **Menu Bar Separator Support**: Updated `_mb()` function to handle `'separator'` menu item type.

### Files Touched

- `libs/settings.py` — **NEW** (~800 lines): Complete Settings GUI implementation
- `HoonyTools.pyw` — Added `_launch_settings()`, `_exit_app()`, exposed `root._dark_mode_var` and `root._toggle_dark`, added keyboard binding, updated `file_items`

---

## v2.0.0 — Major Refactoring: Unified Session, Streamlined UI, Word of God Verse Pane (2026-02-20)

This major release delivers a comprehensive refactoring of credential handling, removes the toolbar combobox in favor of direct menu and button access, and introduces an elegant Bible verse display pane.

### Added

- **File Menu**: New "File" menu added to the menu bar (leftmost position) with "M.View Manager" item for launching the Materialized View Manager tool.
- **"Word of God" Verse Pane**: Elegant Bible verse display replacing the simple centered label:
  - LabelFrame with "Word of God" title styled consistently with object panes
  - Fixed-height white content area with word-wrapped verse text
  - **Previous/Next buttons** for manual navigation through verse history
  - Auto-hide scrollbar appears on hover for long verses
  - Verse history tracking — navigate back to previously shown verses
  - Auto-rotation every ~78 seconds (adds to history)
  - Dark mode support (only inner text area changes, border/title unchanged)
- **Unified Session Management**: New `libs/session.py` replaces separate user and DWH session modules:
  - Symmetric dual-schema support (`schema1` and `schema2`)
  - Dynamic pane labels showing "Not Connected" until authenticated, then username
  - Centralized credential storage and connection tracking
  - `session.get_credentials()`, `session.set_credentials()`, `session.register_connection()`, `session.close_connections()` API
- **On-Demand Authentication**: GUI opens directly without mandatory login prompt; credentials requested only when a tool needs database access.
- **Credentials-First Pattern**: Tools prompt for credentials BEFORE showing their GUI, preventing empty tool windows on cancel.

### Changed

- **Database Connector API**: Changed `force_shared=True/False` parameter to `schema='schema1'|'schema2'` for clarity.
- **Config.ini Structure**: Now uses `[schema1]` and `[schema2]` sections instead of `[user]` and `[dwh]`.
- **Tool Access**: All tools now accessed via left pane buttons or File menu instead of toolbar combobox.
- **Object Pane Labels**: Dynamic labels show connection status — "Not Connected" or authenticated username.
- **Object Count Labels**: Repositioned to right edge of pane title area for better alignment with dynamic schema labels.

### Removed

- **Toolbar Combobox**: Removed the "Select Tool" dropdown and associated `_CustomCombobox` class (~200 lines).
- **Run Button**: No longer needed since tools are launched directly from buttons/menus.
- **Exit Button**: Users now close the application using the window X button (which still performs full cleanup via `safe_exit()`).
- **`libs/dwh_session.py`**: Functionality merged into unified `libs/session.py`.
- **`TOOLS` Dictionary**: Tool registry removed; tools wired directly to buttons/menus.
- **Dark Mode Combobox Styling**: Removed ~150 lines of combobox theming code from `set_panes_dark()` and `set_panes_light()`.

### Fixed

- **Duplicate Credentials Prompt**: Fixed issue where canceling credentials prompted again due to `refresh_schemaX_objects()` being called in `on_finish` callback.
- **Malformed Try-Except Blocks**: Fixed several broken try-except structures in `hoonytools.pyw` with duplicate/orphaned code.
- **Menu Bar Dark Mode**: File menu now properly toggles with View and Help menus in dark mode.

### Files Touched

- `HoonyTools.pyw` — Major refactoring: removed toolbar, added File menu, Word of God verse pane, unified session integration
- `libs/session.py` — **REWRITTEN** (~337 lines): Unified session management for both schemas
- `libs/oracle_db_connector.py` — **REWRITTEN**: New `schema=` parameter API with modal login dialog
- `libs/abort_manager.py` — Updated for new session API
- `libs/dwh_session.py` — **DELETED**: Merged into `libs/session.py`
- `tools/pk_designate_gui.py` — Updated to use new session/connector API
- `tools/index_gui.py` — Updated to use new session/connector API
- `tools/object_cleanup_gui.py` — Updated to use new session/connector API
- `tools/mv_refresh_gui.py` — Updated to use new session/connector API
- `loaders/sql_view_loader.py` — Credentials prompt before GUI, uses pre-established connection
- `loaders/sql_mv_loader.py` — Credentials prompt before GUI, uses pre-established connection
- `loaders/excel_csv_loader.py` — Credentials prompt before GUI, connection persists for multiple loads

---

## v1.5.5 — Integrated Drop Button & Status Indicator (2026-02-20)

This release integrates the Object Dropper functionality directly into the main GUI's left pane, adds comprehensive status indicator support, and introduces sortable column headers with multi-select capability.

### Added

- **Drop Button in Object Panes**: New "Drop" button added to both User and DWH object panes, replacing the standalone Object Dropper tool from the combobox.
- **Multi-Select Support**: Object lists now support Ctrl+click and Shift+click for selecting multiple objects to drop in a single operation.
- **Ctrl+A Select All**: Press Ctrl+A while focused on an object list to select all items.
- **Sortable Column Headers**: Click any column header (Name, Type, Info) to sort ascending (▲); click again to sort descending (▼).
- **INDEX Objects in List**: User-created indexes (excluding system and PK-backing indexes) now appear in the object list with `Table: TABLE_NAME` in the Info column.
- **PRIMARY KEY Objects in List**: Primary key constraints now appear as droppable objects with `Table: TABLE_NAME` in the Info column.
- **MVIEW LOG Objects in List**: Materialized view logs (MLOG$...) now appear with type "MVIEW LOG" and can be dropped individually.
- **Smart Drop Order**: When batch-dropping, TABLEs are dropped first (auto-dropping their indexes/MLOGs), then other objects. Dependent objects selected alongside their parent table are auto-skipped.
- **Force Drop Option**: Error dialog includes "Force Drop" button for TABLEs that uses `CASCADE CONSTRAINTS PURGE` to handle foreign key dependencies.
- **Status Indicator**: Canvas-based colored circle replaces emoji indicator for better visibility:
  - Green: Idle
  - Red: Busy (loading/dropping)
  - Amber: Aborting
- **Status Indicator for Data Loader**: The Excel/CSV loader now updates the main GUI's status indicator during load operations and abort processing.

### Changed

- **Column Renamed**: "PK" column renamed to "Info" for broader use (shows PK columns for tables, parent table for indexes/PKs/MLOGs).
- **Info Column Format**: Tables with primary keys show `PK: col1, col2`; indexes/PKs/MLOGs show `Table: TABLE_NAME`.
- **Object Dropper Removed from Combobox**: The "☑ Object Dropper" entry has been removed from the tool selector; functionality is now integrated into Drop buttons.
- **MV Backing Tables Excluded**: Tables that are backing tables for Materialized Views are now excluded from the list (only the MV entry is shown).

### Fixed

- **ORA-12083 Error**: Materialized Views are no longer incorrectly identified as TABLEs, preventing "must use DROP MATERIALIZED VIEW" errors.
- **ORA-32417 Error**: MLOG objects are now properly dropped using `DROP MATERIALIZED VIEW LOG ON table_name` instead of `DROP TABLE`.
- **Status Indicator Visibility**: Replaced emoji-based status indicator with canvas-drawn circle for consistent, visible colors across all systems.

### Files touched

- `HoonyTools.pyw` — Added Drop buttons, sortable headers, Ctrl+A, status indicator overhaul, updated refresh queries
- `tools/object_cleanup_gui.py` — Added `drop_objects()`, `_drop_table_indexes()`, `_show_error_dialog()`, `_sort_objects_for_drop()` functions
- `loaders/excel_csv_loader.py` — Added `on_status_change` parameter and status callbacks for load/abort operations

---

## v1.5.1 — SQL Preview Window Dark Mode (2026-02-20)

This patch adds pane-only dark mode support to the SQL preview window in the Excel/CSV loader.

### Added

- SQL preview window (`show_sql_preview`) now detects pane-only dark mode via the `Pane.Treeview` ttk style check and applies dark colors to the SQL text area.
- Theme callback registered on the parent window so toggling dark mode while the preview is open updates the SQL text area live.

### Changed

- Only the SQL text area (Text widget) is themed — the window frame, summary label, and buttons remain system default grey, consistent with the pane-only dark mode approach used elsewhere.

### Files touched

- `loaders/excel_csv_loader.py` — `show_sql_preview` function (lines 762-930)

---

## v1.5.0 — Data Loader Overhaul + Index Tool (2026-02-20)

This release delivers a complete overhaul of the Excel/CSV loader with a new structured dialog, tight VARCHAR2 sizing for index-friendly columns, inline index selection, and integrated abort functionality. The auto-indexing of PIDM/TERM/STUDENT_ID columns has been removed in favor of user-controlled indexing.

### Added

- **New Index Management Tool** (`tools/index_gui.py`): Full-featured dialog for managing table indexes with column byte-size display, existing index listing, individual/composite index creation modes, key size pre-validation, and drop index support.
- **Structured Data Loader GUI** (`load_files_gui()`): Replaces the old popup-driven flow with a comprehensive dialog featuring:
  - File list treeview with Add/Remove/Clear controls
  - Excel sheet picker for multi-sheet workbooks
  - Batch mode options (separate tables vs. single merged table)
  - VARCHAR2 sizing toggle (tight sizing with 20% buffer vs. fixed 4000)
  - Load mode selection (Create New / Append / Replace / Upsert)
  - Column preview with max length, Oracle size, and sample values
  - **Index column selection**: Multi-select listbox to choose columns for individual index creation after loading
  - **Upsert configuration**: Key column and update column selectors with scrollbars
  - SQL preview for all load modes including Create New
  - Integrated Abort button (moved from main launcher toolbar)
- **Per-file selection persistence**: Index selections and upsert key/update selections are saved per-file and restored when switching between files in the loader.
- **Auto-apply table rename**: Table name changes are automatically applied when the user tabs out or presses Enter in the rename field.
- **SQL Preview for Create New mode**: Shows CREATE TABLE DDL with column definitions and sample INSERT statement before execution.

### Changed

- **Removed auto-indexing**: The automatic creation of indexes on PIDM/TERM/STUDENT_ID columns in `create_table()` has been removed. Users now explicitly select which columns to index via the loader GUI.
- **Removed special-case column sizing**: The hardcoded VARCHAR2(9) for PIDM/STUDENT_ID and VARCHAR2(6) for TERM fallbacks have been removed from `_col_def()`. All columns now use tight sizing from data analysis or fall back to VARCHAR2(4000).
- **Abort button relocated**: The Abort button has been moved from the main HoonyTools toolbar into the Data Loader dialog where it's contextually relevant. It enables during load operations and handles DWH vs. User schema connections appropriately.
- **Upsert MERGE behavior**: Key columns are now automatically excluded from the update set (Oracle ORA-38104 restriction) instead of failing with an error. An info message is logged when this occurs.
- **Window resizing for Upsert mode**: The loader dialog expands from 860px to 1000px height when Upsert mode is selected to accommodate the configuration pane.

### Fixed

- **Critical bug**: `_execute_load()` was missing the `threading.Thread(target=_worker, daemon=True).start()` call, causing the Load button to do nothing.
- **DPY log noise during abort**: Index creation failures during abort now use `abort_manager.is_expected_disconnect()` to downgrade DPY-1001 errors to debug level.
- **Upsert key column error**: Fixed "Removed key columns from update set" error that blocked upsert operations. Key columns are now silently excluded from updates as required by Oracle MERGE.
- **File list not clearing**: The file list pane now clears automatically after successful load completion.

### Files touched

- `loaders/excel_csv_loader.py` — Major refactor: `load_files_gui()`, `_compute_col_sizes()`, `create_table()` changes, `merge_with_checks()` fix, selection persistence, abort integration
- `tools/index_gui.py` — New file for index management tool
- `HoonyTools.pyw` — Added Index/Load buttons to object panes, removed Abort button from toolbar, removed Excel/CSV Loader from TOOLS dict

---

## v1.4.6 — Dark mode persistence + selection highlight improvements (2026-02-20)

This patch adds persistent dark mode preference storage and improves dark mode visual fidelity across the launcher and tool windows.

### Added

- Dark mode preference now persists across sessions via a `[preferences]` section in `libs/config.ini`. Toggling dark mode writes `dark_mode = true/false`; on next launch the saved preference is restored automatically before `mainloop()`.
- Selection highlight in dark mode changed from grey (`#444444`) to blue (`#2a6bd6`) across all themed widgets (Treeviews, log text, SQL editors, Listbox popups) for improved visibility.
- `logtype` tag (the "Current Log Type" label in MV Manager) now switches to white `selectforeground` when highlighted, in both dark and light modes, so the blue text remains readable against the blue selection background.

### Changed

- Custom in-window "Dark Mode" menu item changed from a plain command to a proper `checkbutton` with indicator dot; also fixed the `_mb()` check-type handler to correctly extract command and variable from a tuple.
- `selectcolor` (checkbutton indicator dot) set to white (`#ffffff`) in dark mode and black (`#000000`) in light mode on both the native `view_menu` and custom in-window submenus, so the toggle indicator is always visible.

### Fixed

- Dark mode menu checkbutton indicator was invisible (black dot on black background) because the custom menu used a `'command'` type instead of `'check'` type — no indicator was rendered at all. Now renders a proper checkbutton with a white dot in dark mode.
- Inconsistency in initial `log_text` dark selection color (`#222222` from `DARK_THEME["border"]`) vs runtime toggle (`#444444`); both now use `#2a6bd6` via `DARK_THEME["selection_bg"]`.

### Files touched

- `HoonyTools.pyw` — `ConfigParser` import, `_save_dark_mode_pref()` helper, persistence in `_toggle_dark()`, startup restore, `selectcolor` on menus, selection highlight color updates (7 locations), custom menu `'check'` type fix
- `loaders/sql_view_loader.py` — dark mode `selectbackground` updated (2 locations)
- `loaders/sql_mv_loader.py` — dark mode `selectbackground` updated (2 locations)
- `tools/mv_refresh_gui.py` — dark mode `selectbackground` updated (2 locations), `logtype` tag `selectforeground` added (3 locations)

---

## v1.4.5 — Pane-only dark mode + modal dialog hygiene (2026-02-20)

This patch refines pane-only dark mode behavior for SQL loaders and hardens dialog parenting so tool windows remain properly modal to the launcher.

### Added

- Shared `safe_messagebox(...)` helper (loaders package) to centralize parented messageboxes with safe fallbacks.

### Changed

- SQL View and SQL MV loaders now apply dark mode only to the content panes (SQL editor + MV name entry), detect theme before widget creation to avoid flash, and register theme callbacks when available (polling fallback retained).
- Messageboxes across MV Manager, Object Cleanup, PK Designate, and Excel/CSV loader now use parented calls for proper modality.
- Oracle connector uses a safe messagebox wrapper for queued errors and login validation.

### Fixed

- Modal dialogs now consistently parent to the active tool window or dialog, reducing focus/stacking issues after prompts.

### Files touched (high level)

- `loaders/sql_view_loader.py`, `loaders/sql_mv_loader.py`, `loaders/__init__.py`
- `tools/mv_refresh_gui.py`, `tools/object_cleanup_gui.py`, `tools/pk_designate_gui.py`
- `loaders/excel_csv_loader.py`, `libs/oracle_db_connector.py`

---

## v1.4.0 — Abort & Prompt Robustness Improvements (2026-02-19)

This release improves the Excel/CSV loader and launcher Abort flow so UI remains responsive and cleanup is robust for both user and shared DWH logins.

### Added

- `abort_manager.register_prompt_event()` / `abort_manager.cancel_prompt_event()` to allow background workers waiting on main-thread prompts to be unblocked when the user clicks Abort.

### Changed

- UI prompt scheduling redesigned: `call_ui(...)` now registers a prompt Event when called from a background thread and polls the result so workers can be woken by Abort. This prevents worker threads from becoming permanently blocked while waiting for main-thread dialogs.
- The launcher `abort_process()` now also cancels any registered prompt Event in addition to destroying active prompt windows and attempting to close registered DB connections.
- `cleanup_on_abort()` in `libs/abort_manager.py` hardened: idempotent, defensive, and logs created tables at start of cleanup. It now downgrades expected DPY-1001 (driver "not connected") exceptions to DEBUG when seen in abort/worker contexts.
- The Excel/CSV loader now runs heavy DB work in a background thread and registers the worker connection with `abort_manager` so abort can attempt a best-effort close.

### Fixed

- Prevent noisy ERROR/WARNING logs during normal abort flows by centralizing DPY-1001 handling in `abort_manager.is_expected_disconnect()` and downgrading expected occurrences to DEBUG.
- Resolved race where fallback cleanup attempted to DROP a table that had already been dropped by the primary cleanup; successfully-dropped tables are now removed from the tracking set to avoid duplicate DROP attempts.
- Avoid `grab_set()` usage on login/preview dialogs which could prevent Abort from being processed; dialogs are now transient/topmost/focused without modal grabs.
- Make hidden-root destruction on early login cancel defensive to prevent NameError when `hidden_root` is absent.

### Files touched (high level)

- `libs/abort_manager.py` — added prompt-event helpers, improved cleanup_on_abort, added is_expected_disconnect usage and created_tables tracking hardening
- `loaders/excel_csv_loader.py` — `call_ui` prompt scheduling changes, background worker launch, per-chunk abort checks, created/staging table registration via `abort_manager`
- `libs/oracle_db_connector.py` — login prompt scheduling now registers/clears prompt Events and no longer uses `grab_set()`
- `HoonyTools.pyw` — `abort_process()` cancels prompt Event, defensive `hidden_root` handling

### Notes

- The abort flow now attempts a best-effort fallback cleanup by opening a fresh connection using saved session credentials when the worker connection has been closed to interrupt it. This is best-effort and will log failures when credentials are unavailable or the drop fails.
- Further improvements recommended: sweep remaining driver error codes for similar downgrade semantics (e.g. DPY-4026) and add per-drop fallback instrumentation for rare failures.

---

## v1.3.7 — Focus & DWH session reliability fixes (2026-02-19)

This patch improves Toplevel/dialog focus and stacking behavior after messageboxes, and makes shared DWH connection registration and cleanup more robust.

### Added

- `ensure_root_on_top()` / `ensure_builder_on_top()` helpers: briefly set a Toplevel as `-topmost` then clear it so tool windows reliably reappear above the main application after modal dialogs.

### Changed

- Parent messagebox dialogs to their Toplevel where applicable (`parent=builder_window`), and call the small `ensure_*_on_top()` helper afterwards to restore stacking. This prevents hidden tool windows after confirmation dialogs.
- Use safe try/except wrappers around `lift()` / `.attributes()` and parented messagebox calls to avoid failures in environments where those attributes are unsupported.

### Fixed

- Auto-register shared DWH connections returned by `get_db_connection(force_shared=True, root=...)` within `libs/oracle_db_connector.py` using a lazy import of `libs.dwh_session`. Registration is best-effort and will not prevent returning the connection on failure.
- Added `dwh_session.cleanup(root)` usage points to ensure registered shared DWH connections are closed and in-memory DWH credentials cleared where appropriate.

### Files touched

- `loaders/sql_view_loader.py` — parented messageboxes, added `ensure_builder_on_top()`, safer DWH register/cleanup calls.
- `tools/object_cleanup_gui.py` — restored from HEAD and updated dialogs to be parented; added `ensure_root_on_top()` helper and called it after dialogs.
- `loaders/sql_mv_loader.py`, `tools/mv_refresh_gui.py`, `libs/oracle_db_connector.py` — earlier session edits (auto-registration and topmost handling) integrated into this release.

### Notes

- Changes are conservative and wrapped with try/except so they are safe on platforms without full support for `-topmost` or when `tk._default_root` is unavailable to static analysis. Please run a linter/IDE pass for remaining non-fatal diagnostics.
- Manual verification: open the SQL View Loader and MV Manager flows and confirm dialogs are parented and their windows reappear on top after dismissing messageboxes.


---

## v1.3.6 — Fix: Ensure DWH connection always closed on early exits (2026-02-19)

This patch fixes a connection leak in the SQL Materialized View Loader when the "Load to DWH" (shared login) option is used but the user cancels or errors out during the materialized-view-log creation flow.

### Fixed

- Wrap the SQL MV Loader `on_submit` flow with a `try/finally` so any `conn` opened by `get_db_connection(force_shared=True)` is always closed, including on early `return` paths and dialog cancellations.
- Close cursors and connections reliably even when DWH credentials are only stored in-memory (`session.dwh_credentials`) and not written to `libs/config.ini`.

### Notes

- This resolves the case where a failed DWH attempt could leave a live connection and later cause unexpected behavior even when the user unchecks the DWH option on a subsequent run.
- No user-visible changes beyond more predictable connection behavior; logging added to help future diagnostics.

### Hotfix

    - Fix: Ensure the main window close button (title-bar X) performs the same full cleanup as the `Exit` button. Previously the X binding used `root.quit`, which only stopped the Tk mainloop and could leave the process in an inconsistent state after certain tool failures. The X now calls the launcher's `safe_exit()` routine so the GUI and any hidden root are destroyed and the process exits reliably.

### Notes (runtime)

- This change harmonizes WM_DELETE_WINDOW behavior with the explicit Exit button, preventing situations where closing a tool then hitting the X on the launcher appeared to do nothing. If you prefer the X to only hide the window (not exit the process), we can adjust to a gentler behavior.

---

## v1.3.5 — UI & DWH Refresh Improvements (2026-02-19)

This patch contains several UI improvements and fixes to the DWH refresh/login flow implemented during the current development session.

### Added / Fixed

- Left-pane object lists: two scrollable lists were added to the main launcher — `User Objects` (populated at launch) and `DWH Objects` (populate on demand via Refresh). They run DB queries on background threads and update the UI safely on the main thread.
- Object counters: compact `X Objects` counters placed beside each LabelFrame title. Counters are positioned to avoid changing tree widths and update after refreshes.
- DWH refresh robustness:
  - Prefer saved DWH credentials from `libs/config.ini` or in-memory `session.dwh_credentials` and attempt background connects without prompting.
  - On tns/tnsnames failures (DPY-4026 / missing tnsnames.ora), schedule a single main-thread login prompt to repair credentials and retry automatically.
  - Initialize the Oracle client early and pre-load saved DWH creds after GUI launch to reduce transient tns lookups.
  - Avoid repeated login prompts and noisy stacktraces for common environment errors; display a friendly status and retry flow instead.
- UI alignment and layout:
  - Centered the toolbar (Select Tool + dropdown + Run/Abort/Exit) across the full launcher window.
  - Adjusted left pane padding to align object lists with the log area top.
  - Removed the small legend beneath the toolbar as requested.

### Notes

- Background DB connections still run in worker threads; all UI dialogs (login prompts) are scheduled on the main thread to remain Tk-safe.
- If your DWH DSN is a TNS name and the Oracle Thick client is used, ensure `tnsnames.ora` or `TNS_ADMIN` is configured. Alternatively use an EZCONNECT style DSN (host:port/service) to bypass tnsnames lookup.


### Fixed

- Prevent raw ORA-12000 popups by gating creates with existing-log dialogs and offering Drop & Recreate flows.
- Avoid false positives caused by stale or permission-limited dictionary entries by requiring physical verification and adding debug instrumentation.
- Graceful handling of KeyboardInterrupt/force-quit while MV Manager GUI is open (clean shutdown and resource cleanup).

### Notes

- Debug info buttons write diagnostic counts and helper meta; consider collecting these when filing issues.
- Next recommended steps: add unit tests for `libs/mv_log_utils.py` and optionally cache per-MV detection results to reduce repeated dictionary reads.

---

## v1.3.0 — Materialized View Manager & Loader Improvements (2026-02-19)

This release adds safer, centralized materialized-view-log detection and management across the SQL MV Loader and the new Materialized View Manager.

### Added

- Shared helper `libs/mv_log_utils.py` with:
  - `detect_tables_from_sql(sql_text)` — conservative table extraction
  - `get_dependent_mviews(cursor, table)` — dependency lookup across USER_/ALL_DEPENDENCIES
  - `detect_existing_mlog(cursor, table)` — conservative, diagnostic-rich MLOG detection
- Materialized View Manager `tools/mv_refresh_gui.py`:
  - Browse user MVs, request COMPLETE refresh, create/reuse/drop MV logs
  - Compact existing-log dialog with DDL preview, dependency list, and debug info
  - Log type selection (WITH ROWID / WITH PRIMARY KEY) and INCLUDING NEW VALUES option
  - Sticky selection after actions and centered window on open
  - Show Refresh Type (ON DEMAND / ON COMMIT) and per-base Current Log Type in info pane
- SQL Materialized View Loader `loaders/sql_mv_loader.py` integrated the shared helper for base-table detection and safer existing-log handling; UI improvements and wider window geometry
- Primary Key Designator tool `tools/pk_designate_gui.py` — UI to inspect tables and safely add/remove PRIMARY KEY constraints (ALTER TABLE flows with confirmation and dependency checks)

### Changed

- Conservative detection: we now only report an existing materialized view log when a physical `MLOG$_<MASTER>` or a resolvable `LOG_TABLE` can be verified; detection returns diagnostic counters to aid debugging.
- Existing-log flows require explicit checkbox acknowledgement before destructive Drop & Recreate; canceling the dialog prevents accidental CREATE attempts.
- Removed FAST/FORCE refresh options from UIs (unsupported in this environment); only COMPLETE refresh offered.

---

## v1.2.2 — Rename Table Cleanup → Object Cleanup; MV / MLOG / PK support (2026-02-18)

This release renames the old Table Cleanup tool to a more capable Object Cleanup tool and extends its capabilities to handle Oracle objects beyond simple tables and views.

### Highlights

- Atomic rename: canonical implementation moved to `tools/object_cleanup_gui.py` and the launcher now imports from it (tool shown in the launcher as **Object Dropper**). The deprecated `tools/table_cleanup_gui.py` file was removed from the tree.
- Added explicit support for dropping MATERIALIZED VIEWs (`DROP MATERIALIZED VIEW`) and materialized view logs (MLOG$ objects) via `DROP MATERIALIZED VIEW LOG ON "schema"."base_table"`.
- Added ability to drop PRIMARY KEY constraints (ALTER TABLE ... DROP CONSTRAINT ...) by listing constraint entries in the selector.
- UI behavior improvements: when a MATERIALIZED VIEW and TABLE share a name the UI prefers the MATERIALIZED VIEW (to avoid accidental drops of the wrong object); object list is deduplicated and sorted deterministically; mouse-wheel scrolling is bound/unbound on enter/leave to avoid Tk errors after window close.

### Notes

- Launcher: `HoonyTools.pyw` now registers the tool as **"☑ Object Dropper"** and imports `drop_user_tables` / `delete_dwh_rows` from `tools.object_cleanup_gui`.
- Backwards compatibility: any scripts or packaged artifacts that referenced the old filename were updated (build/test copies in `build/` and `test_zip/` were adjusted); recommend running smoke tests and CI before shipping.
- Safety: drops still require user confirmation. Test against a development DB before running destructive operations in production.

---

## v1.2.1 — Fix: Preserve saved user creds & session DWH reuse (2026-02-18)

Small but important fixes to ensure credentials are not accidentally overwritten and that DWH logins are reused in-memory during a GUI session.

### Fixes

- Prevent `libs/config.ini` from being clobbered when saving DWH credentials by re-reading and merging the on-disk config before writing.
- Ensure the GUI login populates `session.user_credentials` so user-scoped tools don't re-prompt within the same session.
- Allow in-memory reuse of DWH credentials for the running session even when "Save password" is unchecked (so users are not repeatedly prompted during the same GUI run).

### Notes

- `libs/setup_config.py` now merges DWH changes into an existing `libs/config.ini` by default; `--force` still overwrites the file.

---

## v1.2.0 – Formatted SQL Preview, Copy & Save (2026-02-18)

This release adds a formatted SQL preview for loader operations with convenient copy and save actions, and robustness improvements to the preview UI.

### Enhancements

- Add formatted SQL preview for `APPEND` / `REPLACE` / `UPSERT` flows in the Excel/CSV loader
- Preview is shown by default (Preview SQL checkbox default: checked)
- Preview window displays readable, line-broken SQL with monospace font and scrollbars
- Add `Copy SQL` button to copy formatted SQL to clipboard
- Add `Save to .sql` button to persist the preview to a file via Save dialog
- Upsert flow now loads a temporary staging table and runs `merge_with_checks(..., dry_run=True)` to produce accurate counts and MERGE SQL; staging is dropped after preview or execution
- Avoid fragile `grab_set()` usage; preview windows and selectors are resilient to focus/grab failures and are centered on the primary monitor

### Fixes

- Prevent crashes caused by `grab_set()` failures on some platforms by wrapping grab calls in try/except
- Ensure preview Toplevels are centered (withdraw/deiconify pattern) so they appear reliably on the primary display

---

## v1.1.1 — Credential Isolation Update (2025-04-21)

This release completes a foundational enhancement for multi-schema workflows across all HoonyTools utilities.

### Enhancements

- **Session memory now isolates credentials for DWH and user schema logins**
  - Prevents accidental schema switching when tools are used in mixed order
  - Supports seamless switching between user and DWH tools during the same session
- `session.user_credentials` and `session.dwh_credentials` now independently store logins
- `session.stored_credentials` is used only for displaying the current active user in the footer

### Technical Details

- Refactored `get_db_connection()` in `oracle_db_connector.py` to ensure:
  - `force_shared=True` always uses `session.dwh_credentials`
  - `force_shared=False` always uses `session.user_credentials`
  - Config saving logic is respected per schema and optional per login
- All tools already support schema-scoped connections and require no modification

### Tested Scenarios

- Skipping login at launch, using DWH tool first, then switching to user schema — works correctly
- Save password on either schema — isolated and respected
- UI and credential status display behave as expected

### UI Enhancements

- Added **"Check for Updates"** menu item under Help, linking to the GitHub Releases page
- Cleaned up the **About HoonyTools** popup (removed internal dev notes for a cleaner look)
- Confirmed keyboard shortcut **Alt + H** works to access Help menu (underline behavior is system-controlled)

---

## v1.1.0 – Login System Overhaul, Thread Safety, and Versioned Packaging

This milestone release introduces a secure and consistent login flow, thread-safe execution, session-based memory, and a modernized build system with versioned output.

### Login System Enhancements

- New login prompt with **"Save password"** checkbox
- Credentials saved only if explicitly checked
- If unchecked, login prompt will appear every time
- `config.ini` entries are **auto-removed** when checkbox is unchecked
- Unified login logic across **SCFF**, **MIS**, **Excel**, and **Cleanup** tools

### Thread-Safe Oracle Connections

- MIS loader refactored to accept a passed Oracle connection instead of initializing its own
- All login windows are created on the **main thread**, resolving previous crash issues with large files (e.g., FA and SF)
- Eliminated ghost windows and thread violations

### Config & Session Behavior

- Oracle credentials now persist **per user/schema** only when saved
- Session memory used during a single runtime without forcing save
- Prompt respects session status and login method

### Packaging Overhaul

- Output now goes to `build\v1.1.0\HoonyTools\...`
- Distributable ZIP is created at `dist\HoonyTools_v1.1.0.zip`
- All files are placed inside a top-level `HoonyTools/` folder in the archive
- `libs/config.ini` is automatically **excluded** from the ZIP

### Documentation Updates

- Updated `README.md` and `README.txt` to include:
  - Folder structure
  - Login behavior with checkbox
  - Developer note on threading fix for MIS loaders
- Clarified usage of `HoonyTools.pyw` as the new launcher
- Tools list updated to include **SQL View Loader**

### Notable Fixes

- Resolved crash when loading FA/SF files due to Tkinter thread violations
- `get_db_connection()` now always executes in the main thread

---

## v1.0.3 – Switch to Python Launcher + ZIP Packaging

This release replaces the standalone `.exe` launcher with a Python-based GUI runner (`.pyw` + `run.bat`), allowing HoonyTools to be distributed cleanly as a ZIP without triggering antivirus or requiring expensive code signing.

### Key Changes

- Switched from EXE to `.pyw` launcher (`HoonyTools.pyw`)
- GUI now runs silently via `pythonw`
- Included `run.bat` for terminal-free launching on Windows
- EXE and PyInstaller packaging removed

### Packaging Method Updated

- New structure: `dist/HoonyTools_v1.0.3.zip`
- ZIP contains clean folder layout under `HoonyTools/`
- `RELEASE/` folder excluded from Git
- Build script (`build_pkg.bat`) introduced for repeatable packaging

### Documentation Update

- `README.md` rewritten to match ZIP-based installation and usage
- Setup guidance for Python 3.13+
- Included folder structure and launcher behavior
- New `README.txt` added for Windows users

### Notes

- All original GUI functionality remains intact
- EXE-free model avoids SmartScreen warnings
- Ideal for Python-capable teams, schools, or secure organizations

---

## [v1.0.2] – Auto Indexing + Terminology Cleanup

### New Features

- Added automatic index creation for common keys:
  - SCFF Loader: indexes `STUDENT_ID` and `ACYR`
  - MIS Loader: indexes `GI90_RECORD_CODE`, `GI01_DISTRICT_COLLEGE_ID`, `GI03_TERM_ID`
  - Excel/CSV Loader: indexes `PIDM`, `TERM`, `STUDENT_ID` (if columns exist)

### Enhancements

- Shortened key field types to prevent `ORA-01450` (max key length exceeded)
- Index creation now runs even if table already exists (with safe error handling)
- Added user notice in Excel sheet loader GUI: indexable columns will be indexed
- Optional CSV rename prompt added to match Excel sheet behavior

### Terminology Cleanup

- Replaced all references to “Aid Year” with “academic year (ACYR)”
- Updated README and SCFF loader logic to explain 2324 → 2023 `ACYR` conversion for Banner compatibility

### Docs

- Added Automatic Indexing section to README
- Clarified SCFF loader behavior and folder logic

---

## [v1.0.1] – ACYR Terminology Fix and Licensing Clarification

This release fixes a mislabeling issue across SCFF-related scripts and documentation, where `AIDY` (Aid Year) was mistakenly used instead of the correct term `ACYR` (Academic Year). All relevant code, UI labels, and documentation have been updated to reflect this correction.

In addition, licensing language has been refined across the splash screen, README, and LICENSE files to replace "institutional use" with the more neutral term "enterprise use." This ensures clarity while encouraging responsible adoption within larger teams or departments.

Changes Included:

- Renamed all references of `AIDY` to `ACYR` across:
  - `scff_data_loader.py`
  - `launcher_gui.py`
  - `table_cleanup_gui.py` (now renamed to `object_cleanup_gui.py` — backward-compatible wrapper preserved)
  - `README.md`
- Updated UI labels and logs for consistent terminology
- Reworded licensing language to refer to "enterprise use" instead of "institutional use"
- Splash screen text updated to reflect softer messaging

This update aligns the SCFF tools with naming standards and improves the user experience and adoption clarity for workplace environments.

---

## [v1.0.0] – Initial Public Release: Your Oracle-powered data Swiss Army knife

HoonyTools v1.0.0 is now live!

This marks the first public release of HoonyTools — a portable, no-install Python utility suite designed for analysts and data teams working with Oracle.

Highlights

- **SQL View Loader**  
  Create or replace Oracle views directly from pasted SQL, with support for your own schema or shared DWH.

- **SCFF Loader**  
  Automatically ingests SCFF text files by ACYR. Supports rollback on abort and skips blank/duplicate lines.

- **MIS Loader**  
  Parses fixed-width `.dat` files using dynamic layouts and loads them into safe `_IN` tables. Auto-detects TERM.

- **Excel/CSV Loader**  
  Uploads Excel sheets or CSVs as new tables with custom names. Supports multiple tabs and blank row cleanup.

- **Table Cleanup Tools**  
  Delete SCFF and MIS records by ACYR or TERM. Also includes general-purpose safe table cleanup by schema.

- **Session Login Support**  
  Shared login popup at launch with support for session or DWH schema use across all tools.

- **Abort-Safe Execution**  
  Tools track new tables and rollback inserts on abort, keeping your Oracle schema clean.

GUI Tool Legend

| Icon | Meaning                      |
|------|------------------------------|
| Yes  | Uses your Oracle session login |
| No   | Uses shared DWH schema login  |
| 🆕   | New in this version           |
