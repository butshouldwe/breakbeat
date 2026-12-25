#!/bin/sh
# Prints the code block that follows the first line of README.md that ends with "`NAME`:".
#     sh checks/block.sh NAME
awk -v want="\`$1\`:" '
    !found { found = length($0) >= length(want) && substr($0, length($0) - length(want) + 1) == want; next }
    /^```/ { if (inside) exit; inside = 1; next }
    inside { print }
' "$(dirname "$0")/../README.md"
