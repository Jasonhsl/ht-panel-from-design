#!/usr/bin/env python3
"""Search or rebuild the portable IOCVisual HT system icon catalog (Python 3.9+)."""
import argparse
import collections
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
import tempfile
import xml.etree.ElementTree as ET


DEFAULT_INDEX = Path(__file__).resolve().parents[1] / 'references' / 'system-icons.json'
RESOURCE_ROOTS = ('symbols', 'assets', 'components', 'displays', 'scenes', 'models',
                  'materials', '2D3D集成根目录')
IMAGE_EXTENSIONS = {'.svg', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.ico', '.avif', '.apng'}
KINDS = ('symbol', 'image', 'component')
KEYWORDS = {
    '折线': ('linechart',), '折线图': ('linechart',), '柱状图': ('barchart','columnchart','verticalbar'),
    '饼图': ('piechart','/pie.'), '雷达图': ('radar',), '图表': ('chart',), '仪表盘': ('gauge',),
    '报警': ('alarm',), '告警': ('alarm',), '进度条': ('progressbar',), '表格': ('/table',),
    '开关': ('switch',), '时钟': ('clock',), '导航': ('navigation',), '按钮': ('button',),
    '暖通': ('hvac',), '泵': ('pump',), '水泵': ('pump',), '阀门': ('valve',), '管道': ('pipes','ducts'),
    '储罐': ('tank',), '传感器': ('sensor',), '电机': ('motors','motor'), '风机': ('blower','/fan',),
}


def pixel_length(value):
    if not isinstance(value, str):
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None
    match = re.fullmatch(r'([+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(px|in|cm|mm|pt|pc|Q)?', value.strip(), re.I)
    if not match:
        return None
    unit = (match[2] or 'px').lower()
    scale = {'px': 1, 'in': 96, 'cm': 96/2.54, 'mm': 96/25.4, 'pt': 96/72, 'pc': 16, 'q': 96/101.6}
    number = float(match[1]) * scale[unit]
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else round(number, 6)


def jpeg_size(stream):
    if stream.read(2) != b'\xff\xd8':
        return None
    while stream.read(1) == b'\xff':
        marker = stream.read(1)
        while marker == b'\xff':
            marker = stream.read(1)
        if not marker or marker[0] in (0xD9, 0xDA):
            break
        if marker[0] in (*range(0xD0, 0xD8), 0x01):
            continue
        length = int.from_bytes(stream.read(2), 'big')
        if length < 2:
            break
        if marker[0] in (0xC0,0xC1,0xC2,0xC3,0xC5,0xC6,0xC7,0xC9,0xCA,0xCB,0xCD,0xCE,0xCF):
            segment = stream.read(5)
            if len(segment) == 5:
                height,width = struct.unpack('>HH', segment[1:])
                return [width,height]
            break
        stream.seek(length-2, 1)
    return None


def image_size(file):
    ext = file.suffix.lower()
    with file.open('rb') as stream:
        if ext == '.svg':
            root = ET.parse(stream).getroot()
            if root.tag.rsplit('}',1)[-1] != 'svg':
                raise ValueError('SVG 根元素无效')
            w,h = (pixel_length(root.get(axis)) for axis in ('width','height'))
            if w is not None and h is not None:
                return [w,h]
            box = re.split(r'[\s,]+', root.get('viewBox','').strip())
            if len(box) == 4:
                vw,vh = map(pixel_length,box[2:])
                if vw and vh:
                    return [w or (h*vw/vh if h else vw), h or (w*vh/vw if w else vh)]
            return None
        if ext in ('.jpg','.jpeg'):
            return jpeg_size(stream)
        head = stream.read(32)
        if head.startswith(b'\x89PNG\r\n\x1a\n') and len(head)>=24:
            return list(struct.unpack('>II',head[16:24]))
        if head[:6] in (b'GIF87a',b'GIF89a') and len(head)>=10:
            return list(struct.unpack('<HH',head[6:10]))
        if head[:2]==b'BM' and len(head)>=26:
            if int.from_bytes(head[14:18],'little') == 12:
                return list(struct.unpack('<HH',head[18:22]))
            w,h=struct.unpack('<ii',head[18:26])
            return [w,abs(h)]
        if ext=='.ico' and head[:4]==b'\0\0\1\0' and len(head)>=8:
            return [head[6] or 256,head[7] or 256]
        if head[8:12]==b'WEBP' and len(head)>=30:
            if head[12:16]==b'VP8X':
                return [1+int.from_bytes(head[n:n+3],'little') for n in (24,27)]
            if head[12:16]==b'VP8 ' and head[23:26]==b'\x9d\x01\x2a':
                return [v & 0x3fff for v in struct.unpack('<HH',head[26:30])]
            if head[12:16]==b'VP8L' and head[20]==0x2f:
                bits=int.from_bytes(head[21:25],'little')
                return [(bits&0x3fff)+1,((bits>>14)&0x3fff)+1]
    return None


def image_record(file,uri):
    item = {'uri':uri,'kind':'image'}
    if file.suffix.lower()=='.svg':
        with file.open('rb') as stream:
            header = stream.read(24)
        if header.startswith(b'\x89PNG\r\n\x1a\n') and len(header)==24:
            item.update(size=list(struct.unpack('>II',header[16:24])),issue='png-with-svg-extension')
            return item
    try:
        size = image_size(file)
    except ET.ParseError:
        item['issue'] = 'invalid-svg-xml'
        return item
    if size:
        item['size'] = size
    return item


def binding(attr, declaration):
    if not isinstance(attr,str) or not isinstance(declaration,dict):
        raise ValueError('绑定字段格式无效')
    name = declaration.get('name')
    value_type = declaration.get('valueType')
    return [attr, name if isinstance(name,str) else '', value_type if isinstance(value_type,str) else '']


def component_refs(comps):
    found = set()
    for part in comps:
        if not isinstance(part,dict):
            continue
        key = part.get('type')
        if isinstance(key,str) and key.startswith('components/系统库/') and key.endswith('.json'):
            found.add(key)
        if isinstance(part.get('comps'),list):
            found.update(component_refs(part['comps']))
    return sorted(found)


def definition(file, uri, category):
    obj = json.loads(file.read_text(encoding='utf-8-sig'))
    if not isinstance(obj,dict):
        return None
    dimensions = [obj.get(k) for k in ('width','height')]
    size = [pixel_length(v.get('value') if isinstance(v,dict) else v) for v in dimensions]
    comps = obj.get('comps')
    if isinstance(comps,list) or (isinstance(obj.get('renderHTML'),str) and None not in size):
        item = {'uri':uri, 'kind':'symbol'}
        fields = [binding(b['attr'],b) for b in obj.get('dataBindings',[]) if isinstance(b,dict) and 'attr' in b]
        refs = component_refs(comps or [])
        if refs:
            item['components'] = refs
    elif category=='components' and isinstance(obj.get('func'),str) and isinstance(obj.get('properties',{}),dict):
        item = {'uri':uri,'kind':'component'}
        fields = [binding(attr,value) for attr,value in obj.get('properties',{}).items()]
    else:
        return None
    if None not in size:
        item['size'] = size
    dynamic_size = [axis for axis,v in zip(('width','height'),dimensions) if isinstance(v,dict)]
    if dynamic_size:
        item['dynamicSize'] = dynamic_size
    if fields:
        item['fields'] = fields
    if file.with_suffix('.png').is_file():
        item['preview'] = uri[:-len(file.suffix)]+'.png'
    return item


def scan(root):
    if not (root/'symbols').is_dir():
        raise ValueError('--root 应指向直接包含 symbols 的系统库目录')
    entries = []
    for category in RESOURCE_ROOTS:
        path = root/category
        if not path.is_dir():
            continue
        for file in path.rglob('*'):
            ext = file.suffix.lower()
            if ext not in IMAGE_EXTENSIONS and ext != '.json':
                continue
            if not file.is_file():
                continue
            uri = category+'/系统库/'+file.relative_to(path).as_posix()
            try:
                if ext=='.json':
                    item = definition(file,uri,category)
                elif category in ('assets','symbols') and not (
                        category=='symbols' and ext=='.png' and file.with_suffix('.json').is_file()):
                    item = image_record(file,uri)
                    if 'issue' in item and file.with_suffix('.json').is_file():
                        item['alternative'] = uri[:-len(file.suffix)]+'.json'
                else:
                    continue
            except (ValueError,ET.ParseError,StopIteration) as exc:
                raise ValueError('无法索引 '+uri+'（'+str(exc)+'）') from exc
            if item:
                entries.append(item)
    entries.sort(key=lambda item:item['uri'])
    components = {item['uri'] for item in entries if item['kind']=='component'}
    for entry in entries:
        missing = [key for key in entry.get('components',[]) if key not in components]
        if missing:
            entry.update(issue='missing-system-component',missingComponents=missing)
    return {'schema':1,'entries':entries}


def save(index, path):
    path.parent.mkdir(parents=True,exist_ok=True)
    # One entry per line also makes the catalog directly searchable with rg.
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',newline='\n',dir=path.parent,delete=False) as stream:
            tmp = Path(stream.name)
            stream.write('{"schema":1,"entries":[\n')
            for i,entry in enumerate(index['entries']):
                if i:
                    stream.write(',\n')
                stream.write(json.dumps(entry,ensure_ascii=False,separators=(',',':'),allow_nan=False))
            stream.write('\n]}\n')
        os.replace(tmp,path)
    finally:
        if tmp and tmp.exists():
            tmp.unlink()


def counts(entries):
    return dict(entries=len(entries),
                byKind=dict(sorted(collections.Counter(e['kind'] for e in entries).items())),
                nodeImages=sum(e['kind']!='component' and 'issue' not in e for e in entries),
                issues=dict(sorted(collections.Counter(e['issue'] for e in entries if 'issue' in e).items())),
                symbolsWithBindings=sum(e['kind']=='symbol' and bool(e.get('fields')) for e in entries))


def show(entry, entries):
    result = {k:v for k,v in entry.items() if k!='fields'}
    if entry['kind']=='component':
        result['use'] = 'comps[].type'
        result['usedBy'] = [e['uri'] for e in entries if entry['uri'] in e.get('components',[])]
    else:
        result['use'] = 'resolve-file-issue-first' if 'issue' in entry else 'p.image'
    result['properties' if entry['kind']=='component' else 'dataBindings'] = [
        dict(attr=f[0],name=f[1],valueType=f[2]) for f in entry.get('fields',[])]
    return result


def nonnegative(text):
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError('须为非负整数')
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='cmd',required=True)
    common = argparse.ArgumentParser(add_help=False)
    source = common.add_mutually_exclusive_group()
    source.add_argument('--root',type=Path,help='直接包含 symbols、assets 的本地系统库')
    source.add_argument('--index',type=Path,default=DEFAULT_INDEX,help='已生成的 JSON 索引')
    query = commands.add_parser('search',parents=[common])
    query.add_argument('words',nargs='*',help='URI、绑定字段名、显示名或类型，多个词取交集')
    query.add_argument('--kind',choices=KINDS)
    query.add_argument('--usable',action='store_true',help='只查可直接设置 p.image 且未发现资源错误的项')
    query.add_argument('--offset',type=nonnegative,default=0)
    query.add_argument('--limit',type=nonnegative,default=25)
    query.add_argument('--json',action='store_true')
    detail = commands.add_parser('show',parents=[common])
    detail.add_argument('uri',help='search 给出的完整逻辑 URI')
    commands.add_parser('stats',parents=[common])
    build = commands.add_parser('rebuild')
    build.add_argument('--root',required=True,type=Path)
    build.add_argument('--output',type=Path,default=DEFAULT_INDEX)
    args = parser.parse_args()
    if args.root:
        catalog = scan(args.root)
    else:
        catalog = json.loads(args.index.read_text(encoding='utf-8-sig'))
        if catalog.get('schema')!=1 or not isinstance(catalog.get('entries'),list):
            raise ValueError('索引格式与当前脚本不匹配')
    entries = catalog['entries']
    if args.cmd=='rebuild':
        save(catalog,args.output)
    if args.cmd in ('rebuild','stats'):
        result = counts(entries)
    elif args.cmd=='show':
        entry = next((r for r in entries if r['uri']==args.uri),None)
        if entry is None:
            raise ValueError('索引内没有该 URI，可先用 search 查询')
        result = show(entry,entries)
    else:
        terms = [(key.casefold(),*KEYWORDS.get(key,())) for key in args.words]
        hits = []
        for e in entries:
            if args.kind and e['kind']!=args.kind:
                continue
            if args.usable and (e['kind']=='component' or 'issue' in e):
                continue
            haystack = ' '.join([e['uri'],*(v for field in e.get('fields',[]) for v in field)]).casefold()
            if all(any(word in haystack for word in variants) for variants in terms):
                hits.append({k:e[k] for k in ('uri','kind','size','issue','alternative') if k in e})
        page = hits[args.offset:args.offset+args.limit]
        after = args.offset+len(page)
        result = dict(total=len(hits),offset=args.offset,limit=args.limit,
                      nextOffset=after if page and after<len(hits) else None,items=page)
        if not args.json:
            for item in page:
                size = ' × '.join(map(str,item.get('size',[])))
                print(item['kind'],item['uri'],size,item.get('issue',''),sep='\t')
            print(f"共 {len(hits)} 项，本页 {len(page)} 项，offset={args.offset}"+
                  (f"，下一页 --offset {after}" if result['nextOffset'] is not None else ''))
            return
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=='__main__':
    for handle in (sys.stdout,sys.stderr):
        if hasattr(handle,'reconfigure'):
            handle.reconfigure(encoding='utf-8')
    try:
        main()
    except (OSError,ValueError) as error:
        sys.exit(str(error))
