find . -type f -printf '%s\t%p\n' | sort -t$'\t' -k1,1nr | head -n 3 | cut -f2-
