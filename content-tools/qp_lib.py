import os, re, html, json, collections
U=os.environ.get('WP_UPLOADS_BASE', 'https://scaryhourspodcast.com/wp-content/uploads/')
SHADOW='0px 16px 40px 0px rgba(17,20,24,0.22)'
def hexmix(a,b,t):
    A=[int(a[i:i+2],16) for i in (1,3,5)];B=[int(b[i:i+2],16) for i in (1,3,5)]
    return '#'+''.join('%02x'%round(x+(y-x)*t) for x,y in zip(A,B))
def icon(id_,url,w=72,center=False):
    al=',"align":"center"' if center else ''
    cl=' aligncenter' if center else ''
    return (f'<!-- wp:image {{"id":{id_},"width":"{w}px","sizeSlug":"full","linkDestination":"none"{al},"className":"flow-icon","style":{{"spacing":{{"margin":{{"bottom":"12px"}}}}}}}} -->\n'
     f'<figure class="wp-block-image{cl} size-full is-resized flow-icon" style="margin-bottom:12px"><img src="{url}" alt="" class="wp-image-{id_}" style="width:{w}px;height:auto"/></figure>\n<!-- /wp:image -->\n\n')
CITE='<em style="font-size:0.8em;color:#9aa0a6;font-weight:400;font-style:italic">%s</em>'
def rich(t):
    t=html.escape(t,quote=False)
    t=re.sub(r'\[\[(.+?)\]\]',lambda m:' '+CITE%m.group(1),t)
    t=re.sub(r'\*\*(.+?)\*\*',r'<strong style="color:#f5f7fa">\1</strong>',t)
    return t
def para(t,color='#d6dae0',size=16,mb=8,lh='1.55',weight=None,center=False,tr=None):
    ty='"fontSize":"%dpx","lineHeight":"%s"'%(size,lh)+(',"fontWeight":"%s"'%weight if weight else '')+(',"textAlign":"center"' if center else '')
    st='color:%s;margin-top:0;margin-bottom:%dpx;font-size:%dpx;line-height:%s'%(color,mb,size,lh)+(';font-weight:%s'%weight if weight else '')
    cls='has-text-color'+(' has-text-align-center' if center else '')
    return ('<!-- wp:paragraph {"style":{"color":{"text":"%s"},"typography":{%s},"spacing":{"margin":{"top":"0","bottom":"%dpx"}}}%s} -->\n'
            '<p class="%s" style="%s">%s</p>\n<!-- /wp:paragraph -->\n\n')%(color,ty,mb,'' ,cls,st,rich(t))
def kick(t,color,mb=4,size=11,center=False):
    ty='"fontSize":"%dpx","fontWeight":"800","letterSpacing":"2px","textTransform":"uppercase","lineHeight":"1.2"'%size+(',"textAlign":"center"' if center else '')
    cls='flow-ind has-text-color'+(' has-text-align-center' if center else '')
    return ('<!-- wp:paragraph {"className":"flow-ind","style":{"color":{"text":"%s"},"typography":{%s},"spacing":{"margin":{"top":"0","bottom":"%dpx"}}}} -->\n'
     '<p class="%s" style="color:%s;margin-top:0;margin-bottom:%dpx;font-size:%dpx;font-weight:800;letter-spacing:2px;line-height:1.2;text-transform:uppercase">%s</p>\n<!-- /wp:paragraph -->\n\n')%(color,ty,mb,cls,color,mb,size,html.escape(t,quote=False))
def h2s(t,size='clamp(22px, 2.2vw, 30px)'):
    return ('<!-- wp:heading {"style":{"color":{"text":"#f5f7fa"},"typography":{"fontSize":"%s","fontWeight":"800","lineHeight":"1.15","letterSpacing":"-0.3px"},"spacing":{"margin":{"top":"0","bottom":"10px"}}}} -->\n'
    '<h2 class="wp-block-heading has-text-color" style="color:#f5f7fa;margin-top:0;margin-bottom:10px;font-size:%s;font-weight:800;letter-spacing:-0.3px;line-height:1.15">%s</h2>\n<!-- /wp:heading -->\n\n')%(size,size,html.escape(t,quote=False))
def name(t,color='#f5f7fa'):
    return ('<!-- wp:paragraph {"className":"flow-ind","style":{"color":{"text":"%s"},"typography":{"fontSize":"19px","fontWeight":"800","letterSpacing":"0","lineHeight":"1.2"},"spacing":{"margin":{"top":"0","bottom":"6px"}}}} -->\n'
     '<p class="flow-ind has-text-color" style="color:%s;margin-top:0;margin-bottom:6px;font-size:19px;font-weight:800;letter-spacing:0;line-height:1.2">%s</p>\n<!-- /wp:paragraph -->\n\n')%(color,color,html.escape(t,quote=False))
def sp(h): return '<!-- wp:spacer {"height":"%dpx"} -->\n<div style="height:%dpx" aria-hidden="true" class="wp-block-spacer"></div>\n<!-- /wp:spacer -->\n\n'%(h,h)
def group(inner,*,bg,pad,left,leftw,rad,align=False,shadow=True,side='#2c3138',sidew=1):
    pt,pr,pb,pl=pad
    sides=''.join('"%s":{"color":"%s","width":"%dpx","style":"solid"},'%(k,side,sidew) for k in ('top','right','bottom'))
    jb='{"radius":"%dpx",%s"left":{"color":"%s","width":"%dpx","style":"solid"}}'%(rad,sides,left,leftw)
    sp_='{"padding":{"top":"%s","right":"%s","bottom":"%s","left":"%s"}}'%(pt,pr,pb,pl)
    style='"style":{"spacing":%s,"border":%s,"color":{"background":"%s","text":"#f5f7fa"}%s}'%(sp_,jb,bg,',"shadow":"%s"'%SHADOW if shadow else '')
    css='border-radius:%dpx;'%rad+''.join('border-%s-color:%s;border-%s-style:solid;border-%s-width:%dpx;'%(k,side,k,k,sidew) for k in ('top','right','bottom'))
    css+='border-left-color:%s;border-left-style:solid;border-left-width:%dpx;'%(left,leftw)
    css+='color:#f5f7fa;background-color:%s;padding-top:%s;padding-right:%s;padding-bottom:%s;padding-left:%s'%(bg,pt,pr,pb,pl)
    if shadow: css+=';box-shadow:%s'%SHADOW
    cls='wp-block-group'+(' alignwide' if align else '')+' has-text-color has-background'
    return ('<!-- wp:group {%s%s} -->\n<div class="%s" style="%s">%s</div>\n<!-- /wp:group -->\n\n')%('"align":"wide",' if align else '',style+',"layout":{"type":"default"}',cls,css,inner.rstrip('\n'))

def refhtml(t):
    t=html.escape(t,quote=False)
    t=re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)',lambda m:'<a href="%s" style="color:#f59e0b;text-decoration:underline">%s</a>'%(m.group(2),m.group(1)),t)
    t=re.sub(r'\*([^*]+)\*',r'<em>\1</em>',t)
    return t
def _rp(t,color,size,mt,mb,weight=None):
    st='color:%s;margin-top:%dpx;margin-bottom:%dpx;font-size:%dpx;line-height:1.5'%(color,mt,mb,size)+(';font-weight:%s'%weight if weight else '')
    ty='"fontSize":"%dpx","lineHeight":"1.5"'%size+(',"fontWeight":"%s"'%weight if weight else '')
    return ('<!-- wp:paragraph {"style":{"color":{"text":"%s"},"typography":{%s},"spacing":{"margin":{"top":"%dpx","bottom":"%dpx"}}}} -->\n'
            '<p class="has-text-color" style="%s">%s</p>\n<!-- /wp:paragraph -->\n\n')%(color,ty,mt,mb,st,refhtml(t))
USED_SRC=set()
def srcdd(key):
    groups=S[key]; assert groups,key; USED_SRC.add(key)
    body=''
    for k,(lab,refs) in enumerate(groups):
        body+=_rp(lab,'#f5f7fa',14,10 if k else 8,4,'800')
        for r in refs: body+=_rp(r,'#9aa0a6',13,0,4)
    summ='<span class="tq-t" style="display:inline-block;vertical-align:middle;padding:11px 0;font-size:13px;font-weight:800;letter-spacing:0.5px;color:#f59e0b">Sources</span>'
    return ('<!-- wp:details {"className":"tq src","style":{"color":{"text":"#f59e0b"},"typography":{"fontSize":"16px"},"spacing":{"margin":{"top":"10px","bottom":"0"}}}} -->\n'
            '<details class="wp-block-details tq src has-text-color" style="color:#f59e0b;margin-top:10px;margin-bottom:0;font-size:16px"><summary>'+summ+'</summary>'+body.strip()+'</details>\n<!-- /wp:details -->\n\n')
PADC='clamp(16px, 2.6vw, 26px)'
def card(inner,acc,bg='#1c1f24',shadow=True,sidec='#2c3138'):
    return group(inner,bg=bg,pad=(PADC,PADC,PADC,PADC),left=acc,leftw=3,rad=14,shadow=shadow,side=sidec)
def wrap(items,gap=14,align=False,constrained=None):
    lay='{"type":"constrained","contentSize":"%s"}'%constrained if constrained else '{"type":"default"}'
    return ('<!-- wp:group {%s"style":{"spacing":{"blockGap":"%dpx"}},"layout":%s} -->\n<div class="wp-block-group%s">'%('"align":"wide",' if align else '',gap,lay,' alignwide' if align else '')
            +'\n\n'.join(x.rstrip('\n') for x in items)+'</div>\n<!-- /wp:group -->\n\n')
def grid(items,cols,minw):
    return ('<!-- wp:group {"layout":{"type":"grid","columnCount":%d,"minimumColumnWidth":"%s"}} -->\n<div class="wp-block-group">'%(cols,minw)
            +'\n\n'.join(x.rstrip('\n') for x in items)+'</div>\n<!-- /wp:group -->\n\n')
CONN=('<!-- wp:paragraph {"align":"wide","className":"flow-ind","style":{"color":{"text":"#f59e0b"},"typography":{"textAlign":"center","fontSize":"28px","fontWeight":"800","letterSpacing":"0","textTransform":"none","lineHeight":"1"},"spacing":{"margin":{"top":"12px","bottom":"12px"}}}} -->\n'
 '<p class="has-text-align-center alignwide flow-ind has-text-color" style="color:#f59e0b;margin-top:12px;margin-bottom:12px;font-size:28px;font-weight:800;letter-spacing:0;line-height:1;text-transform:none">\u25bc</p>\n<!-- /wp:paragraph -->\n\n')
def CONNS(col):
    return ('<!-- wp:paragraph {"className":"flow-ind","style":{"color":{"text":"%s"},"typography":{"textAlign":"center","fontSize":"24px","fontWeight":"800","letterSpacing":"0","textTransform":"none","lineHeight":"1"},"spacing":{"margin":{"top":"0","bottom":"0"}}}} -->\n'
 '<p class="has-text-align-center flow-ind has-text-color" style="color:%s;margin-top:0;margin-bottom:0;font-size:24px;font-weight:800;letter-spacing:0;line-height:1;text-transform:none">\u25bc</p>\n<!-- /wp:paragraph -->\n\n')%(col,col)
def header_card(i,total,kicker,title,lede,col):
    inner=icon(*STEPI,44).rstrip('\n')+'\n\n'+kick('%d of %d \u00b7 %s'%(i,total,kicker),col,8,13)+h2s(title)+para(lede,'#d6dae0',17,0)
    return card(inner,col)
def person(nm,tag,lines,col):
    inner=name(nm)+kick(tag,col,8)+''.join(para(l,'#d6dae0',15,8 if k<len(lines)-1 else 0) for k,l in enumerate(lines))+srcdd(nm)
    return card(inner,col)
def section(i,total,kicker,title,lede,col,boxes_html):
    return wrap([header_card(i,total,kicker,title,lede,col),boxes_html],14,align=True)
