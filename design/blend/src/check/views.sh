#!/bin/bash
# views.sh w h  every way of drawing the graph
cd $SCRATCH; . ./env.sh
S=""
for v in ${V:-force tree timeline galaxy brain islands city spiral ocean radial arc map treemap tessellation matrix subway}; do
 S="$S;;js:(()=>{const s=document.getElementById('graph-layout');s.value='$v';s.dispatchEvent(new Event('change',{bubbles:true}))})();;wait:${T:-3500};;shot:v-$v"
done
IFS=$'\n'; node a/g2.js $1 $2 $(echo "${S:2}" | sed 's/;;/\n/g')
