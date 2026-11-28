from PIL import Image,ImageDraw,ImageFilter
import numpy as np
SS=8
def canvas(n=64): return Image.new('RGBA',(n*SS,n*SS),(0,0,0,0))
def fin(im,n=64): return im.resize((n,n),Image.LANCZOS)
def P(pts): return [(x*SS,y*SS) for x,y in pts]
def player_arrow():
    im=canvas(); d=ImageDraw.Draw(im)
    out=[(32,3),(56,58),(32,46),(8,58)]
    sh=canvas(); ImageDraw.Draw(sh).polygon(P([(x+1.5,y+2) for x,y in out]),fill=(0,0,0,150)); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3*SS)))
    d.polygon(P(out),fill=(25,18,5,255))
    inn=[(32,10),(50,52),(32,42),(14,52)]
    d.polygon(P(inn),fill=(255,214,60,255))
    d.polygon(P([(32,10),(32,42),(14,52)]),fill=(255,240,150,255))  # lit left half
    return fin(im)
def entry_arrow():
    im=canvas(); d=ImageDraw.Draw(im)
    d.polygon(P([(32,8),(52,54),(32,44),(12,54)]),fill=(30,5,5,255))
    d.polygon(P([(32,15),(46,48),(32,40),(18,48)]),fill=(230,50,50,255))
    return fin(im)
def chest():
    im=canvas(); d=ImageDraw.Draw(im)
    d.rounded_rectangle(P([(6,14),(58,54)]),radius=6*SS,fill=(25,15,5,255))
    d.rounded_rectangle(P([(10,18),(54,50)]),radius=4*SS,fill=(150,85,35,255))
    d.rectangle(P([(10,30),(54,34)]),fill=(235,190,60,255))
    d.rectangle(P([(16,18),(20,50)]),fill=(235,190,60,255)); d.rectangle(P([(44,18),(48,50)]),fill=(235,190,60,255))
    d.rounded_rectangle(P([(27,26),(37,40)]),radius=2*SS,fill=(255,225,90,255),outline=(25,15,5,255),width=2*SS)
    d.rectangle(P([(10,18),(54,21)]),fill=(190,115,55,255))
    return fin(im)
def boss():
    im=canvas(); d=ImageDraw.Draw(im)
    d.ellipse(P([(8,6),(56,50)]),fill=(25,5,5,255)); d.rounded_rectangle(P([(18,38),(46,60)]),radius=4*SS,fill=(25,5,5,255))
    d.ellipse(P([(12,10),(52,46)]),fill=(235,225,205,255)); d.rounded_rectangle(P([(22,38),(42,56)]),radius=3*SS,fill=(235,225,205,255))
    d.ellipse(P([(18,22),(30,34)]),fill=(170,20,20,255)); d.ellipse(P([(34,22),(46,34)]),fill=(170,20,20,255))
    d.polygon(P([(32,34),(28,41),(36,41)]),fill=(40,10,10,255))
    for x in (26,32,38): d.rectangle(P([(x-1,46),(x+1,56)]),fill=(40,10,10,255))
    return fin(im)
