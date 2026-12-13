function printCollage(stage,slides,index,photo,duration,preset){
 const layout=preset.layout,style=layout.cardStyle||{},path=layout.cameraPath||[];
 const single=layout.boardMode==='single',grid=layout.boardMode==='grid';
 const group=Math.floor(index/10),slot=index%10;
 const target=path.length?path[index%path.length]:{};
 function point(i){
   if(single)return [0,0,.76];
   if(grid)return [(i%3-1)*.52,(Math.floor(i/3)-1)*.52,.46];
   const [x,y,z]=printPositions[i%10];return [x+Math.floor(i/10)*2.24,y,z];
 }
 let board=stage.querySelector('.instantPrint');
 if(!board||board.recipe!==preset){
   board=document.createElement('section');board.className='instantPrint';board.recipe=preset;
   board.style.background=layout.backdrop||'#202330';
   board.camera=node(board,'article');board.cards=new Map();stage.replaceChildren(board);
 }
 const camera=board.camera,cards=board.cards;
 const focusIndex=target.card===undefined?index:Math.min(slides.length-1,Math.floor(index/path.length)*path.length+target.card);
 const overview=target.overview&&slides.length>1;
 const [cx,cy,w]=point(focusIndex);
 const zoom=single?target.zoom||1:overview?target.zoom||1:target.zoom||(.78/w);
 const centerX=(overview&&!grid?group*2.24:cx)+(target.panX||0),centerY=(overview&&!grid?0:cy)+(target.panY||0);
 const indices=new Set([index,focusIndex]);
 if(!single){
   // At most twelve cards. Keep nearby prints across board boundaries.
   const pool=[];
   for(let i=Math.max(0,focusIndex-19);i<=Math.min(slides.length-1,focusIndex+19);i++){
     const [x,y]=point(i);pool.push([i,Math.hypot((x-centerX)/1.78,y-centerY)]);
   }
   pool.sort((a,b)=>a[1]-b[1]);
   for(const [i] of pool){if(indices.size>=12)break;indices.add(i)}
 }
 for(const [i,card] of cards)if(!indices.has(i)){card.remove();cards.delete(i)}
 for(const i of indices){
   if(cards.has(i))continue;
   const card=node(camera,'div'),slide=slides[i],[x,y,size]=point(i);
   cards.set(i,card);
   card.style.transform='translate3d('+(100*x)+'%,'+(100*y)+'%,0) scale('+size+')';
   card.style.setProperty('--border',(style.border??3)+'%');
   card.style.setProperty('--chin',(style.bottomChin??6)+'%');
   if(style.dropShadow===false)card.style.boxShadow='none';
   const fields={actor:slide.actor_name,filename:slide.file?.name||slide.original_filename||slide.filename,date:(slide.created_at||slide.date||'').toString().slice(0,10)};
   const caption=(style.caption||[]).map(k=>fields[k]).filter(Boolean).join(' · ');
   node(card,'small',caption||String(i+1).padStart(2,'0'));
   if(slide.thumb){const mini=node(card,'img');mini.decoding='async';mini.src=slide.thumb}
   else {
     // Decode one thumbnail at a time and release its original bitmap immediately.
     board.queue=(board.queue||Promise.resolve()).then(async()=>{
       if(!card.isConnected)return;
       const blob=slide.file instanceof Blob?slide.file:await (await fetch(slide.url)).blob();
       if(!card.isConnected)return;
       const bitmap=await createImageBitmap(blob);
       try{
         if(!card.isConnected)return;
         const c=document.createElement('canvas');c.width=c.height=320;
         const n=Math.min(bitmap.width,bitmap.height);
         c.getContext('2d').drawImage(bitmap,(bitmap.width-n)/2,(bitmap.height-n)/2,n,n,0,0,320,320);card.prepend(c);
       }finally{bitmap.close()}
     }).catch(()=>{});
   }
 }
 board.querySelector('.featuredPrint')?.remove();
 photo.className='featuredPrint';cards.get(index).append(photo);
 for(const [i,c] of cards)c.style.zIndex=i===focusIndex?100:Math.round(point(i)[2]*100);
 const end='translate(-50%,-50%) rotate('+(target.tilt||0)+'deg) scale('+zoom+') translate3d('+(-centerX*100)+'%,'+(-centerY*100)+'%,0)';
 const initial=camera.style.transform?getComputedStyle(camera).transform:end+' scale(1.28)';
 camera.getAnimations().forEach(a=>a.cancel());camera.style.transform=end;
 if(!matchMedia('(prefers-reduced-motion: reduce)').matches)camera.animate([{transform:initial},{transform:end}],{duration:Math.min(duration*.8,preset.seconds*1000),easing:preset.easing==='overshoot'?'cubic-bezier(.2,1.45,.45,1)':preset.easing||'ease-in-out'});
 return board;
}