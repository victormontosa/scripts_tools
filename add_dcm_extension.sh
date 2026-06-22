
#!/bin/bash

# Verificar si se pasó una ruta como argumento
if [ -z "$1" ]; then
    echo "Uso: $0 /ruta/del/directorio"
    exit 1
fi

directorio_base="$1"

# Verificar si la ruta es un directorio válido
if [ ! -d "$directorio_base" ]; then
    echo "La ruta proporcionada no es un directorio válido."
    exit 1
fi

# Buscar y renombrar archivos sin extensión
find "$directorio_base" -type f ! -name "*.*" | while read -r archivo; do
    mv "$archivo" "$archivo.dcm"
    echo "Renombrado: $archivo -> $archivo.dcm"
done
