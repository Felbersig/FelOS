# FelOS session environment
export QT_QPA_PLATFORMTHEME=gtk3
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) export PATH="$HOME/.local/bin:$PATH" ;; esac
