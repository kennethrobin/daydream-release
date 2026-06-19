"""
Daydream plugin loader shim  (Mina Systems)
============================================
This file is the only Python text Cinema 4D parses for Daydream. All real
plugin logic lives in the compiled native extension `daydream_core.pyd`,
which sits next to this file in the plugins folder.

For shipping, this shim is encrypted by Maxon's Source Protector
(c4dpy -g_encryptPypFile=...) into `daydream.pypv`. Cinema 4D loads .pypv
exactly the same way as .pyp, so the deployed layout is:

    %APPDATA%\\Maxon\\Maxon Cinema 4D 20XX_<HEX>\\plugins\\daydream\\
        daydream.pypv             <- this file, encrypted
        daydream_core*.pyd        <- compiled plugin (the meat)
        presets.json              <- plain data

Plugin ID 1060858 is provisional; will be replaced with a PluginCafe-issued
ID before any non-beta release (see plan Phase 0).
"""
import os
import sys
import c4d

# Make sure C4D can locate `daydream_core.pyd` even though the plugin folder
# is not on the default sys.path. Without this, `import daydream_core` fails
# even though the .pyd is sitting right next to this file.
_PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
if _PLUGIN_DIR not in sys.path:
    sys.path.insert(0, _PLUGIN_DIR)

try:
    import daydream_core
except Exception as exc:
    # Log to the C4D Python console with enough breadcrumbs for the user to
    # diagnose without needing the source tree.
    print("[Daydream] Failed to import daydream_core: {}".format(exc))
    print("[Daydream] Plugin folder: {}".format(_PLUGIN_DIR))
    print("[Daydream] sys.path[0:3]: {}".format(sys.path[0:3]))
    raise

# Cinema 4D executes plugin files as __main__ during its boot sequence.
if __name__ == "__main__":
    if not daydream_core.register():
        print("[Daydream] daydream_core.register() returned False -- plugin not loaded.")


# ---------------------------------------------------------------------------
# Extensions-menu icon (deferred registration)
# ---------------------------------------------------------------------------
# Registering the menu glyph during the initial RegisterCommandPlugin call is
# unreliable: that runs so early in C4D's boot that the bitmap subsystem is not
# ready, BaseBitmap.InitWith() returns empty, and the command falls back to the
# default "Aa" placeholder. By the time C4D emits C4DPL_PROGRAM_STARTED the
# bitmap loader works, so we (re)register the icon under the plugin ID then.
_MENU_ICON_REF = None  # keep a hard ref so C4D's icon entry is not GC'd


def PluginMessage(mid, data):
    global _MENU_ICON_REF
    if mid == c4d.C4DPL_PROGRAM_STARTED:
        try:
            bmp = daydream_core._load_menu_icon()
            if bmp is not None:
                c4d.gui.UnregisterIcon(daydream_core.PLUGIN_ID)
                c4d.gui.RegisterIcon(daydream_core.PLUGIN_ID, bmp)
                _MENU_ICON_REF = bmp
        except Exception as exc:
            print("[Daydream] menu icon refresh failed: {}".format(exc))
    return True
