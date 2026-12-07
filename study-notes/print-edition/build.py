from pathlib import Path
import re,json,html,hashlib,unicodedata
from bs4 import BeautifulSoup
from weasyprint import HTML
import fitz
import sys
R=Path(__file__).resolve().parent; W=R/'build'
W.mkdir(parents=True,exist_ok=True)
SOURCE=Path(sys.argv[1]) if len(sys.argv)>1 else R.parent/'index.html'
soup=BeautifulSoup(SOURCE.read_bytes(),'html.parser')
def data(id):return json.loads(soup.find(id=id).string)
texts=[x for x in data('texts') if x['group']!='work' and x['id'] not in {'65540','63588','63799','64012','64008'}]; edits=data('plan-edits'); papers=data('papers'); guide=data('writing-playbook')['guide']
E=html.escape
out=[]; toc=[]; expected=[]
CJK=re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')
mnemonics=['\u679c\u984c\u30fb\u6cd5\u8b49\u30fb\u7fa9\u6e90','\u5f15\u984c\u30fb\u6cd5\u8b49\u30fb\u7fa9\u5c55','\u9700\u89e3\u30fb\u8b49\u968e\u30fb\u5408\u7528','\u4f4d\u57fa\u30fb\u652f\u8f49\u8ca2','\u5834\u65e8\u30fb\u4f8b\u30fb\u806f\u7d50','\u4e8b\u7531\u30fb\u7a0b\u679c\u7fa9','\u5f15\u4eba\u30fb\u96e3\u8f49\u30fb\u8ca2\u5c55','\u5f15\u5be6\u884c','\u65e8\u8981\u8fa6']
# Source markdown is intentionally simple. Preserve its visible wording and links.
def inline(s):
    pat=re.compile(r'\*\*([^*]+)\*\*|\[([^\]]+)\]\((https?://[^)\s]+)\)|\*([^*]+)\*')
    parts=[];i=0
    for m in pat.finditer(s):
        parts.append(E(s[i:m.start()]));i=m.end()
        if m[1]:parts.append('<strong>'+E(m[1])+'</strong>')
        elif m[2]:parts.append('<a href="'+E(m[3],quote=True)+'">'+E(m[2])+'</a>')
        else:parts.append('<em>'+E(m[4])+'</em>')
    parts.append(E(s[i:]));return ''.join(parts)
def clean(s):return BeautifulSoup(inline(s),'html.parser').get_text()
def lang(s):return 'zh' if len(CJK.findall(s))>max(0,len(s)*.035) else 'en'
def p(s,cl='',l=None,md=False,record=True):
    if record:expected.append(clean(s) if md else s)
    l=l or lang(s); v=inline(s) if md else E(s)
    if 'bullet-list' in cl:v='\u2022 '+v
    if s.startswith('\u2022 '):cl+=' bullet'
    return f'<p class="{l} {cl}" lang="'+('zh-Hant' if l=='zh' else 'en')+'">'+v+'</p>'
def heading(s,tag='h3',l=None,cl='',record=True,md=False):
    if record:expected.append(clean(s) if md else s)
    l=l or lang(s);return f'<{tag} class="{l} {cl}">'+(inline(s) if md else E(s))+f'</{tag}>'
def start(id,title,section,major=None,kind='reading',indent=1,addtoc=True):
    if addtoc:toc.append((id,title,indent))
    out.append(f'<section id="{id}" class="chapter {kind}"><div class="running">{E(section)}</div>')
    if major:out.append(heading(major,'h1',cl='major',record=False))
    out.append(heading(title,'h2',cl='chapter-title'))
def end():out.append('</section>')
def generic_md(raw):
    h=[]
    for line in raw.splitlines():
        line=line.strip()
        if not line:continue
        m=re.match(r'^(#{1,4})\s+(.*)',line)
        if m:h.append(heading(m[2],'h3' if len(m[1])<=3 else 'h4',md=True));continue
        if line.startswith('- '):h.append(p(line[2:],'bullet-list',md=True));continue
        if re.fullmatch(r'\*\*[^*]+\*\*',line):h.append(heading(line[2:-2],'h4',md=True));continue
        h.append(p(line,md=True))
    return ''.join(h)
# Guide: parse all source subsections, retaining question text and exact bilingual examples.
blocks=re.split(r'^##\s+',guide,flags=re.M); gblock=blocks[1]; gt,body=gblock.split('\n',1)
genres=re.split(r'^###\s+',body,flags=re.M)[1:]
assert len(genres)==9
for gi,g in enumerate(genres):
    name,raw=g.split('\n',1); name=re.sub(r'^\d+\.\s*','',name)
    start('genre'+str(gi+1),name,'\u5beb\u4f5c\u6846\u67b6',major='\u5beb\u4f5c\u6846\u67b6' if gi==0 else None,kind='guide')
    out.append('<p class="mnemonic">'+E(mnemonics[gi])+'</p>')
    # Convert into question-level rows (two variants per question where applicable).
    variants=re.split(r'^####\s+',raw,flags=re.M)
    keys=mnemonics[gi].replace('\u30fb','')
    qpat=re.compile(r'^\*\*(\d+\. .+|\u958b\u7bc7\u793a\u4f8b|\u6982\u8ff0\u7bc4\u4f8b)\*\*\s*$',re.M)
    def entries(t):
        ms=list(qpat.finditer(t)); intro=t[:ms[0].start()].strip() if ms else t.strip(); es=[]
        for i,m in enumerate(ms):es.append((m[1],t[m.end():ms[i+1].start() if i+1<len(ms) else len(t)].strip()))
        return intro,es
    sets=[]; extra=''
    if len(variants)>1:
        if variants[0].strip():out.append(generic_md(variants[0]))
        for v in variants[1:]:
            label,t=v.split('\n',1); intro,es=entries(t);sets.append((label,intro,es))
        if len(sets)==1:out.append(p(sets[0][0],'case'))
    else:
        # usage in the strategy chapter is printed before its example rows.
        match=re.search(r'^- \*\*\u904b\u7528\uff1a\*\*.*$',raw,re.M)
        if match:extra=match[0];raw=raw.replace(extra,'')
        intro,es=entries(raw);sets=[('',intro,es)]
    for label,intro,es in sets:
        if intro:out.append(generic_md(intro))
    rows=[]; last=[]
    for q,txt in sets[0][2]:
        match=re.match(r'^(\d+)\. (.+)',q)
        if not match:
            last.append((q,txt));continue
        question=match[2]; expected.append(question)
        key=keys[int(match[1])-1]
        left=f'<div class="prompt-key">{E(key)}</div><div class="prompt">{E(question)}</div>'
        right=[]
        for label,intro,es in sets:
            t=dict(es)[q]
            if len(sets)>1:right.append(heading(label,'h4',cl='variant'))
            right.append(generic_md(t))
        rows.append('<tr><td>'+left+'</td><td>'+''.join(right)+'</td></tr>')
    out.append('<table class="guide-table"><colgroup><col style="width:22%"><col style="width:78%"></colgroup><thead><tr><th>\u63d0\u793a</th><th>\u4e2d\u82f1\u793a\u4f8b</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>')
    if extra:out.append(generic_md(extra))
    for q,txt in last:out.append(heading(q,'h3'));out.append(generic_md(txt))
    end()
for i,block in enumerate(blocks[2:]):
    name,raw=block.split('\n',1);start('guide'+str(i),name,'\u5beb\u4f5c\u6846\u67b6',kind='guide other-guide');out.append(generic_md(raw));end()
# Exact website default text: official planning originals, edited news/features; unedited supplements.
assert len(texts)==25
GROUPS=[('plan','\u4e94\u5e74\u767c\u5c55\u898f\u5283'),('supplement','\u88dc\u5145\u8cc7\u6599'),('news','\u65b0\u805e\u7a3f'),('feature','\u79d1\u7814\u6587\u7ae0')]
# Heading identification: explicit numbering in official documents, feature's actual short subheads.
headpat=re.compile(r'^(?:[\uff08(][\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341]+[\uff09)]|\d+\.\s|\d+\.\d+|\u4e00\u6838\u5fc3|\u96d9\u5f15\u64ce|\u56db\u652f\u6490|[124] (?:Hub|Engines|Supports))')
credit=re.compile(r'^(?:\u539f\u6587\u64b0\u7a3f|\u539f\u6587\u7de8\u8f2f|\u539f\u6587\u82f1\u6587\u7ffb\u8b6f|\u5716\uff1a|\u4f86\u6e90\uff1a|Original (?:text|Chinese text|Chinese editor|English translation):|Photo:|Source:)')
featureheads={'myum-2026nov-f1':{'zh':[1,9,15,21,27],'en':[1,10,17,23,29]},'64017':{'zh':[1,5,9,14],'en':[1,5,9,14]},'64006':{'zh':[1,5,9,13,18,22,26,30],'en':[1,5,9,13,18,22,26,30]},'64012':{'zh':[1,6,10,14],'en':[1,6,10,14]},'64018':{'zh':[1,5,9,13],'en':[1,5,9,13]},'64015':{'zh':[1,5,10,15],'en':[1,5,10,15]},'64008':{'zh':[1,7,14,19],'en':[1,7,14,19]},'64010':{'zh':[1,6,11,17],'en':[1,6,11,17]}}
manifest=[]
for group,gtitle in GROUPS:
    rows=[x for x in texts if x['group']==group]
    for i,x in enumerate(rows):
        v=x if group in ('plan','work','supplement') else edits.get(x['id'],x)
        id='ref-'+x['id'];start(id,v['zt'],gtitle,major=gtitle if i==0 else None)
        if x.get('date'):out.append(p(x['date'],'meta',l='en'))
        if x.get('excerpt'):out.append('<p class="meta">\u7bc0\u9304</p>')
        if x.get('sourceZh') or x.get('sourceEn'):
            # The patent feature deliberately hides source links/notes on the website.
            if x['id']!='myum-2026nov-f1':
                links=[]
                for l,key,label in [('zh','sourceZh','\u4e2d\u6587\u539f\u6587'),('en','sourceEn','English source')]:
                    if x.get(key):links.append('<a href="'+E(x[key],quote=True)+'">'+E(label)+'</a>')
                out.append('<p class="meta">'+' &nbsp; '.join(links)+'</p>')
                for key in ('sourceNote','sourceNoteEn'):
                    if x.get(key):out.append(p(x[key],'meta'))
        for l in ('zh','en'):
            if l=='en':out.append(heading(v['et'],'h2',l='en',cl='english-title'))
            for j,t in enumerate(v[l]):
                if credit.match(t):out.append(p(t,'credit',l=l));continue
                h=(group in ('plan','work','supplement') and len(t)<175 and headpat.match(t)) or j in featureheads.get(x['id'],{}).get(l,[])
                if h:out.append(heading(t,'h3',l=l))
                else:out.append(p(t,l=l))
        manifest.append({'id':x['id'],'group':group,'title':v['zt'],'version':'original' if v is x else 'edited','zh_paragraphs':len(v['zh']),'en_paragraphs':len(v['en']),'source_excerpt':bool(x.get('excerpt'))})
        end()
for i,paper in enumerate(papers):
    title='\u8a66\u5377 '+paper['id']+'  '+paper['zt'];start('exam-'+paper['id'],title,'\u6a21\u64ec\u8a66\u5377',major='\u6a21\u64ec\u8a66\u5377' if i==0 else None,kind='exam')
    out.append(heading(paper['et'],'h3',l='en',cl='subtitle'));out.append(p('90\u5206\u9418\uff5c100\u5206\uff5c\u8a13\u7df4\u5047\u8a2d','meta'))
    for mi,m in enumerate(paper['materials']):
        out.append(heading(m['title'],'h3',cl='material-title material-'+str(mi+1)))
        for line in m['p']:out.append(p(line,l=m['lang']))
    for q in paper['qs']:
        out.append('<div class="question">');out.append(heading(q['title'],'h3'));out.append(p(str(q['marks'])+'\u5206\uff5c\u5efa\u8b70'+str(q['minutes'])+'\u5206\u9418','meta'));out.append(p(q['task'],l=q['lang']));out.append('</div>')
    end()
for i,paper in enumerate(papers):
    start('ans-'+paper['id'],'\u8a66\u5377 '+paper['id']+'  '+paper['zt'],'\u53c3\u8003\u7b54\u6848\u53ca\u8a55\u5206\u91cd\u9ede',major='\u53c3\u8003\u7b54\u6848\u53ca\u8a55\u5206\u91cd\u9ede' if i==0 else None,kind='answers')
    for q in paper['qs']:
        out.append(heading(q['title'],'h3'));out.append(p(str(q['marks'])+'\u5206','meta'))
        for j,line in enumerate(q['answer']):out.append(p(line,'answer-head' if j==0 else '',l=q['lang']))
        if q.get('criteria'):
            out.append(heading('\u8a55\u5206\u91cd\u9ede','h4',record=False))
            for c in q['criteria']:out.append(p(c['label']+'\uff08'+str(c['marks'])+'\u5206\uff09','bullet-list',l='zh'))
    end()
# Build navigable contents with target counters and bookmark hierarchy.
groups=[('01','\u5beb\u4f5c\u6846\u67b6',lambda a:a.startswith('genre') or a.startswith('guide'))]
for group,gtitle in GROUPS:groups.append(('',gtitle,lambda a,g=group:any('ref-'+x['id']==a and x['group']==g for x in texts)))
groups.extend([('','\u6a21\u64ec\u8a66\u5377',lambda a:a.startswith('exam-')),('','\u53c3\u8003\u7b54\u6848\u53ca\u8a55\u5206\u91cd\u9ede',lambda a:a.startswith('ans-'))])
contents=['<section class="contents chapter"><div class="running">\u76ee\u9304</div><h1>\u76ee\u9304</h1><p class="en contents-en">Contents</p>']
for j,(_,title,predicate) in enumerate(groups):
    items=[(id,t) for id,t,_ in toc if predicate(id)]
    contents.append('<div class="toc-group"><h3 class="toc-heading">'+E(title)+'</h3>')
    for id,t in items:contents.append(f'<a class="toc-line" href="#{id}">{E(t)}</a>')
    contents.append('</div>')
contents.append('</section>')
css='''
@page{size:A4;margin:19mm 22mm 19mm 26mm;@top-right{content:string(run);font:8pt "Noto Sans CJK TC";color:#555;}@bottom-right{content:counter(page);font:9pt "Noto Serif";color:#444;}}
@page:left{margin-left:22mm;margin-right:26mm;@top-left{content:string(run);font:8pt "Noto Sans CJK TC";color:#555;}@top-right{content:none;}@bottom-left{content:counter(page);font:9pt "Noto Serif";color:#444;}@bottom-right{content:none;}}
@page cover{@top-left{content:none;}@top-right{content:none;}@bottom-left{content:none;}@bottom-right{content:none;}}
html{font-family:"Noto Serif CJK TC",serif;font-size:11pt;color:#171717;line-height:1.54;}body{margin:0;} .cover{page:cover;height:258mm;display:flex;justify-content:center;align-items:center;font:14pt "Noto Sans CJK TC";} .chapter{break-before:page;} .running{string-set:run content();font-size:0;line-height:0;height:0;visibility:hidden;}
h1,h2,h3,h4,p{margin:0;} h1,h2,h3,h4{break-after:avoid;line-height:1.35;font-family:"Noto Sans CJK TC",sans-serif;font-weight:700;} h1{font-size:22pt;margin:0 0 12pt;} h1.major{font-size:19pt;margin-bottom:11pt;} h2.chapter-title{font-size:17pt;margin-bottom:9pt;} h2.english-title{font-family:"Noto Serif",serif;font-size:14pt;margin:12pt 0 8pt;} h3{font-size:12pt;margin:10pt 0 5pt;} h3.en,h4.en{font-family:"Noto Sans",sans-serif;font-size:11.4pt;} h4{font-size:10.5pt;margin:7pt 0 4pt;}
p{margin:0 0 6pt;orphans:2;widows:2;overflow-wrap:break-word;} p.zh{text-align:justify;} p.en{font-family:"Noto Serif","Noto Serif CJK TC",serif;font-size:10.25pt;line-height:1.45;text-align:left;} .meta,.credit,.case{font-family:"Noto Sans CJK TC",sans-serif!important;font-size:9pt!important;line-height:1.42!important;color:#505050;text-align:left!important;margin-bottom:5pt;} .credit{margin-bottom:2pt;} .bullet{padding-left:10pt;text-indent:-10pt;} .bullet-list{padding-left:10pt;position:relative;margin-bottom:4pt;} .bullet-list::before{content:"\u2022";position:absolute;left:0;} a{color:inherit;text-decoration:underline;} .mnemonic{font:700 13pt/1.35 "Noto Sans CJK TC";margin:0 0 6pt;letter-spacing:.06em;}
.guide-table{width:100%;table-layout:fixed;border-collapse:collapse;margin-top:7pt;margin-bottom:9pt;} .guide-table thead{display:table-header-group;} .guide-table tr{break-inside:avoid;} .guide-table th{font:700 10pt/1.35 "Noto Sans CJK TC";border-top:.8pt solid #333;border-bottom:.65pt solid #555;text-align:left;padding:5pt 6pt;} .guide-table td{border-bottom:.35pt solid #bbb;vertical-align:top;padding:5pt 6pt;} .guide-table td p.zh{font-size:10.5pt;line-height:1.48;margin-bottom:4pt;} .guide-table td p.en{font-family:"Noto Sans","Noto Sans CJK TC";font-size:10.25pt;line-height:1.4;margin-bottom:4pt;} .guide-table td p:last-child{margin-bottom:0;} .prompt-key{font:700 12pt/1.3 "Noto Sans CJK TC";margin-bottom:3pt;} .prompt{font:10pt/1.43 "Noto Sans CJK TC";} .variant{font-size:9.5pt;margin:0 0 3pt;} .variant:not(:first-child){margin-top:6pt;} .other-guide h3{font-size:13pt;margin-top:13pt;} .other-guide h4{font-size:11pt;}
.exam .material-title,.exam .question h3,.answers h3{border-top:.45pt solid #aaa;padding-top:7pt;} .exam .question{break-inside:avoid;} .exam .subtitle{font-family:"Noto Serif";font-size:13pt;margin-top:0;} .answers .answer-head{font-weight:700;} .contents h1{margin:0 0 2pt;} .contents-en{font-size:11pt!important;margin-bottom:13pt;} .toc-group{break-inside:avoid;margin-bottom:8pt;} .toc-heading{font-size:12pt;margin:5pt 0 3pt;} .toc-line{display:block;text-decoration:none;font:10.5pt/1.5 "Noto Sans CJK TC";margin:0 0 1pt;padding-left:9pt;} .toc-line::after{content:leader(".") target-counter(attr(href),page);font-family:"Noto Serif";}
'''
css += """
/* A single, restrained bookmark hierarchy and typesetting adjustments for short tails. */
h3,h4,.english-title{bookmark-level:none;}
.contents h1{bookmark-level:1;}
.chapter-title{bookmark-level:2;}
.bullet-list{position:static;padding-left:10pt;text-indent:-10pt;}
.bullet-list::before{content:none;}
#guide2{break-before:auto;margin-top:16pt;}
#guide2 .running{height:0;}
#ref-p5 p,#ref-kt-supplement p,#ref-64018 p,#ref-64015 p{margin-bottom:4.5pt;}
#ref-p5 p.zh,#ref-kt-supplement p.zh,#ref-64018 p.zh,#ref-64015 p.zh{line-height:1.49;}
#ref-p5 p.en,#ref-kt-supplement p.en,#ref-64018 p.en,#ref-64015 p.en{line-height:1.42;}
#ref-kt-supplement h3{margin-top:7pt;}
#ref-64018 .credit,#ref-64015 .credit{margin-bottom:2pt;}
#exam-B .material-2{break-before:page;}
#ref-kt-supplement p{margin-bottom:3pt;}
#ref-kt-supplement p.zh{line-height:1.43;}
#ref-kt-supplement p.en{line-height:1.38;}
#ref-kt-supplement h2.english-title{margin-top:7pt;margin-bottom:5pt;}
#ref-kt-supplement .major{margin-bottom:7pt;}
"""
# Ensure running headers match chapter starts and no web UI appears in print.
html_doc='<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>\u7b46\u8a18 Notes</title><style>'+css+'</style></head><body><section class="cover">\u7b46\u8a18 Notes</section>'+''.join(contents)+''.join(out)+'</body></html>'
(W/'book.html').write_text(html_doc); (W/'expected.json').write_text(json.dumps(expected,ensure_ascii=False));(W/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
output=W/'Notes_selected_book_edition.pdf'
HTML(filename=str(W/'book.html')).write_pdf(output)
print('PDF',output,output.stat().st_size)
doc=fitz.open(output);print('Pages',len(doc),'reference paragraphs',sum(x['zh_paragraphs']+x['en_paragraphs'] for x in manifest),'expected text blocks',len(expected),'bookmarks',len(doc.get_toc()))
# Check the extracted text for every source block, ignoring whitespace and compatibility glyphs.
def norm(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t)).replace('\u00ad','')
page_texts=[p.get_text(clip=fitz.Rect(0,49,p.rect.width,p.rect.height-49)) for p in doc]
actual=norm(''.join(page_texts));missing=[t for t in expected if norm(t) not in actual]
(W/'missing.json').write_text(json.dumps(missing,ensure_ascii=False,indent=2))
print('Unmatched text blocks',len(missing)); print('sample missing',[(len(t),t[:120]) for t in missing[:12]])
print('first toc',doc.get_toc()[:8]); print('last toc',doc.get_toc()[-8:]);
# Render every page at contact-sheet scale; detailed pages sampled separately.
from PIL import Image,ImageDraw
thumbs=[]
for i,pg in enumerate(doc):
 pix=pg.get_pixmap(matrix=fitz.Matrix(.39,.39),alpha=False);im=Image.frombytes('RGB',[pix.width,pix.height],pix.samples); thumbs.append(im)
 if i in {1,2,3,4,5,8,15,20,30,40,50,60,70,80,90,100,110,len(doc)-1}:pg.get_pixmap(matrix=fitz.Matrix(1.25,1.25),alpha=False).save(W/f'page-{i+1}.png')
for k in range(0,len(thumbs),20):
 batch=thumbs[k:k+20]; tw,th=batch[0].size; canvas=Image.new('RGB',(5*(tw+14),4*(th+28)),(218,218,218));draw=ImageDraw.Draw(canvas)
 for j,im in enumerate(batch):
  x=(j%5)*(tw+14)+7;y=(j//5)*(th+28)+6;canvas.paste(im,(x,y));draw.text((x,y+th+4),str(k+j+1),fill='black')
 canvas.save(W/f'contact-{k+1}.png')
print('Rendered all pages')
