"""Build, inspect and pack a portable HT 2D drawing tree. Python 3.9+."""
import argparse
import json
import math
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile

SKILL = Path(__file__).resolve().parents[1]
SYMBOLS = dict(text='text', heading='heading', metric='metric', box='surface', svg='artwork', progress='progress',
               chart='trend', table='data-table', tab='tab')
NATIVE_NODES = {'native-text': 'ht.Text', 'native-shape': 'ht.Node'}
ROOTS = {'assets', 'symbols', 'displays', 'components', 'models', 'scenes', 'materials'}
TAB_SWITCH = """__ht__function(event,data,view){
    var group=data.a('_panelTabGroup'), key=data.a('_panelTabKey');
    data.getDataModel().each(function(item){
        if(item.a('_panelTabGroup')!==group)return;
        var active=item.a('_panelTabKey')===key;
        if(item.a('_panelTabRole')==='button')item.a('active',active);
        else if(item.a('_panelTabRole')==='content')item.s('2d.visible',active);
    });
}"""

def check(ok, message):
    if not ok:
        raise ValueError(message)

def number(value):
    return type(value) in (int, float) and math.isfinite(value)

def logical(path):
    check(isinstance(path,str) and path and not any(c in path for c in '\\:\x00'), '非法资源路径 '+str(path))
    parts=path.split('/')
    check(not any(p in ('','.','..') for p in parts), '请用正斜杠相对路径 '+path)
    return path

def resource_path(path):
    logical(path)
    check(path.split('/')[0] in ROOTS, '未知资源根目录 '+path)
    return path

def external_system(path):
    return len(path.split('/'))>2 and path.split('/')[1]=='系统库'

def dump(obj):
    return (json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def make_display(page,bundle,scale,put_template):
    name=logical(page['name'])
    size=page['size']
    check(len(size)==2 and all(number(v) and v>0 for v in size),f'{name} 的画布尺寸无效')
    ox,oy=page.get('origin',[0,0])
    check(number(ox) and number(oy),'origin 须为 HT 逻辑坐标')
    tabs=page.get('tabs',{})
    nodes=[];tags=set();buttons={};content=set()
    for item in page['nodes']:
        tag=item['tag'];kind=item['kind']
        check(isinstance(tag,str) and tag.strip() and tag not in tags,f'{name} 的 tag 重复或为空 {tag}')
        tags.add(tag)
        rect=item['rect']
        check(len(rect)==4 and all(number(v) for v in rect) and min(rect[2:])>0,f'{tag} 的 rect 无效')
        x,y,w,h=[v/scale for v in rect]
        attrs=dict(item.get('attrs',{}))
        props={'displayName':item.get('label',tag),'tag':tag,'position':{'x':ox+x+w/2,'y':oy+y+h/2},'width':w,'height':h}
        node_class = NATIVE_NODES.get(kind, 'ht.Node')
        if kind == 'symbol':
            props['image'] = resource_path(item['image'])
        elif kind not in NATIVE_NODES:
            check(kind in SYMBOLS,'未知 kind '+str(kind))
            props['image'] = put_template(SYMBOLS[kind])
        if 'dataBindings' in item:props['dataBindings']=item['dataBindings']
        styles=dict(item.get('styles',{}))
        if kind == 'native-text':
            check('text' in styles, f'{tag} 的原生文字请写入 styles.text')
        if kind == 'native-shape':
            check('shape' in styles, f'{tag} 的原生形状请写入 styles.shape')
        styles.setdefault('_uuid',str(uuid.uuid5(uuid.NAMESPACE_URL,'ht-panel/'+bundle+'/'+name+'/'+tag)))
        styles.setdefault('preventDefaultWhenInteractive',False)
        if 'tab' in item:
            tab=item['tab'];group=tab['group'];key=tab['key']
            check(group in tabs and isinstance(key,str) and key,'页签配置缺少有效默认值或 key '+tag)
            button=kind=='tab'
            attrs.update(_panelTabGroup=group,_panelTabKey=key,_panelTabRole='button' if button else 'content')
            if button:
                check(key not in buttons.setdefault(group,set()),'同组页签 key 重复 '+tag)
                buttons[group].add(key)
                attrs['active']=key==tabs[group]
                styles.update(interactive=True,onUp=TAB_SWITCH,onClick=TAB_SWITCH)
            else:
                content.add((group,key))
                styles['2d.visible']=key==tabs[group]
        elif kind=='tab':
            raise ValueError('页签按钮需要 tab.group 与 tab.key '+tag)
        nodes.append({'c':node_class,'i':len(nodes)+1,'p':props,'s':styles,'a':attrs})
    for group,key in tabs.items():
        check(key in buttons.get(group,set()),'找不到默认页签 '+group)
    for group,key in content:check(key in buttons.get(group,set()),'没有对应按钮 '+group+'/'+key)
    check(nodes,'图纸中没有节点 '+name)
    return {'v':page.get('version','8.0.1'),'p':{'background':page.get('background','rgba(0,0,0,0)'),
            'layers':[{'name':'0','visible':True,'selectable':True,'movable':True,'editable':True}],
            'autoAdjustIndex':False,'hierarchicalRendering':True},
            'a':{'fitContent':True,'pannable':False},'d':nodes,
            'contentRect':{'x':ox,'y':oy,'width':size[0]/scale,'height':size[1]/scale}}

def build(spec_path, destination):
    spec_path=spec_path.resolve();spec=read_json(spec_path)
    bundle=logical(spec['bundle']); scale=spec.get('designScale',1)
    check(number(scale) and scale>0,'designScale 须为正数')
    files={}
    for key,value in spec.get('resources',{}).items():
        key=resource_path(key)
        check(not external_system(key),'系统库用逻辑路径引用 '+key)
        logical(value)
        src=(spec_path.parent/value).resolve()
        check(spec_path.parent in src.parents and src.is_file(),'找不到本地资源 '+value)
        files[key]=src.read_bytes()
    def template(name):
        source=SKILL/'assets/symbols/panel-kit'/(name+'.json')
        path=f'symbols/{bundle}/panel-kit/{name}.json'
        raw=source.read_bytes()
        check(path not in files or raw==files[path],'模板名称与自定义资源冲突 '+path)
        files[path]=raw
        return path
    for page in spec['pages']:
        path='displays/'+bundle+'/'+logical(page['name'])+'.json'
        check(path not in files,'图纸重复 '+path)
        files[path]=dump(make_display(page,bundle,scale,template))
    validate(files)
    dst=destination.resolve()
    check(not dst.exists() or (dst.is_dir() and not any(dst.iterdir())),'请选择新的或空的生成目录')
    dst.mkdir(parents=True,exist_ok=True)
    for k,raw in files.items():
        p=dst/k;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
    return len(files)

def tree_files(root):
    root=root.resolve()
    parts={}
    for p in root.rglob('*'):
        if p.is_file():
            check(root in p.resolve().parents,'资源不应逃出打包目录 '+str(p))
            parts[p.relative_to(root).as_posix()]=p.read_bytes()
    return parts

def zip_files(path):
    with ZipFile(path) as z:
        check(z.testzip() is None,'ZIP CRC 校验失败')
        parts={}
        for item in z.infolist():
            if item.is_dir():continue
            check(item.filename not in parts,'ZIP 有同名条目 '+item.filename)
            parts[item.filename]=z.read(item)
        return parts

def validate(files,require_previews=False,system=None,project=None):
    docs={};names=set()
    for k,b in files.items():
        resource_path(k)
        check(k.casefold() not in names,'大小写冲突 '+k)
        names.add(k.casefold())
        if k.endswith('.json'):
            try:docs[k]=json.loads(b.decode('utf-8-sig'))
            except (UnicodeDecodeError, ValueError) as exc:raise ValueError('JSON 无效 '+k) from exc
        if require_previews and k.startswith(('displays/','symbols/')) and k.endswith('.json'):
            png=files.get(k[:-5]+'.png',b'')
            check(len(png)>24 and png[:8]==b'\x89PNG\r\n\x1a\n' and int.from_bytes(png[16:20],'big')>0 and int.from_bytes(png[20:24],'big')>0,'请生成有效缩略图 '+k)
    def ref(path):
        resource_path(path)
        if external_system(path):
            if system is not None:
                parts=path.split('/')
                check((system/parts[0]/Path(*parts[2:])).is_file(),'当前系统库缺少 '+path)
        else:
            check(path in files or (project is not None and (project/path).is_file()),'找不到私有资源 '+path)
    def strings(obj):
        if isinstance(obj,dict):
            for v in obj.values():yield from strings(v)
        elif isinstance(obj,list):
            for v in obj:yield from strings(v)
        elif isinstance(obj,str):yield obj
    drawings=[(k,d) for k,d in docs.items() if k.startswith('displays/')]
    check(drawings,'包根目录缺少 displays/ 下的 HT 图纸')
    for key,d in drawings:
        check(isinstance(d,dict) and isinstance(d.get('d'),list),'图纸缺少节点数组 '+key)
        ids=set();tags=set()
        for n in d['d']:
            p=n.get('p',{});i=n.get('i');t=p.get('tag')
            check(i is not None and i not in ids,'重复或无效节点 ID '+key);ids.add(i)
            if t:
                check(t not in tags,'同图纸 tag 重复 '+t);tags.add(t)
            if isinstance(p.get('image'),str) and p['image'].split('/')[0] in ROOTS:ref(p['image'])
    for obj in docs.values():
        for val in strings(obj):
            if val.partition('/')[0] in ROOTS and re.fullmatch(r'[^\n\r"<>]+\.(json|svg|png|jpe?g|gif|webp|woff2?|ttf|otf)',val,re.I):
                ref(val)
    return len(drawings)

def main():
    parser=argparse.ArgumentParser(description=__doc__);cmd=parser.add_subparsers(dest='cmd',required=True)
    b=cmd.add_parser('build');b.add_argument('spec',type=Path);b.add_argument('staging',type=Path)
    for command in ('check','pack'):
        sub=cmd.add_parser(command);sub.add_argument('input',type=Path)
        if command=='pack':
            sub.add_argument('zip',type=Path)
            sub.add_argument('--force',action='store_true')
        sub.add_argument('--require-previews',action='store_true')
        sub.add_argument('--system-library',type=Path);sub.add_argument('--project-root',type=Path)
    args=parser.parse_args()
    if args.cmd=='build':
        print('Staged',build(args.spec,args.staging),'files in',args.staging);return
    files=tree_files(args.input) if args.input.is_dir() else zip_files(args.input)
    total=validate(files,args.require_previews,args.system_library,args.project_root)
    if args.cmd=='pack':
        target=args.zip.resolve()
        check(args.input.is_dir() and args.input.resolve() not in target.parents,'请将 ZIP 输出到 staging 之外')
        check(target.suffix.lower()=='.zip','输出文件须为 .zip')
        check(not target.exists() or args.force,'文件已存在，请换名称或显式 --force')
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as temp:p=Path(temp.name)
        try:
            with ZipFile(p,'w',ZIP_DEFLATED,compresslevel=6) as z:
                for k in sorted(files):z.writestr(k,files[k])
            check(zip_files(p)==files,'成品与输入资源不一致')
            os.replace(p,target)
        finally:
            if p.exists():p.unlink()
    print(total,'drawing(s),',len(files),'file(s) OK')
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError) as error:sys.exit(str(error))

