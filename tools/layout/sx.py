"""Minimal KiCad S-expression parser/serializer that keeps token spans for surgical edits."""
import re, sys

TOK = re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+)', re.S)

class Node(list):
    start = 0
    end = 0

def parse(text):
    stack = []
    root = None
    pos = 0
    n = len(text)
    while True:
        m = TOK.match(text, pos)
        if not m:
            break
        tok = m.group(1)
        tstart = m.start(1)
        pos = m.end()
        if tok == '(':
            node = Node()
            node.start = tstart
            if stack:
                stack[-1].append(node)
            stack.append(node)
        elif tok == ')':
            node = stack.pop()
            node.end = pos
            if not stack:
                root = node
                break
        else:
            if tok.startswith('"'):
                tok = ('S', bytes(tok[1:-1], 'utf-8').decode('unicode_escape') if '\\' in tok else tok[1:-1])
            stack[-1].append(tok)
    return root

def val(x):
    return x[1] if isinstance(x, tuple) else x

def head(n):
    return n[0] if isinstance(n, Node) and n and isinstance(n[0], str) else None

def children(n, name):
    return [c for c in n if isinstance(c, Node) and head(c) == name]

def child(n, name):
    c = children(n, name)
    return c[0] if c else None

def prop(sym, name):
    for p in children(sym, 'property'):
        if val(p[1]) == name:
            return val(p[2])
    return None
