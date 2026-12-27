# save.sh screens...  : all eight pictures of each screen, one theme at a time (theme is stored on the server)
export SAVE=1
for t in dark light; do for d in now blend; do sh1 $d $t 1366 "$@" & sh1 $d $t 390 "$@" & done; wait; done
