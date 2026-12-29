awk '{print $1}' | sort | uniq -c | awk '{print $1, $2}' | sort -k1,1nr -k2,2 | head -n 3
