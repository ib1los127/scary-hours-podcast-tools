/* Shia Issues sample: (1) on phones start the evidence and replies folds closed; (2) open a fold if a link points inside it; (3) mark the current argument in the rail. */
(function(){
  var folds=[].slice.call(document.querySelectorAll('details.shp-fold'));
  if(window.matchMedia('(max-width:900px)').matches){folds.forEach(function(d){d.removeAttribute('open');});}
  function openFor(el){for(var p=el;p;p=p.parentElement){if(p.tagName==='DETAILS')p.open=true;}}
  function fromHash(){if(location.hash.length>1){var t=document.getElementById(decodeURIComponent(location.hash.slice(1)));if(t){openFor(t);t.scrollIntoView();}}}
  window.addEventListener('hashchange',fromHash);fromHash();
  var items=[].slice.call(document.querySelectorAll('.shp-menu-item')),heads=[];[1,2,3,4].forEach(function(i){['','-evidence'].forEach(function(s){var e=document.getElementById('argument-'+i+s);if(e)heads.push([e,i-1]);});});
  heads.sort(function(a,b){return a[0].compareDocumentPosition(b[0])&4?-1:1;});if(!items.length)return;var tick=false;
  function mark(){tick=false;var y=window.innerHeight*0.35,cur=-1;
    heads.forEach(function(h){if(h[0].getBoundingClientRect().top<y)cur=h[1];});
    items.forEach(function(it,i){var on=i===cur;it.classList.toggle('is-current',on);var a=it.querySelector('a');if(a){if(on)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');}});}
  window.addEventListener('scroll',function(){if(!tick){tick=true;requestAnimationFrame(mark);}},{passive:true});mark();
})();
