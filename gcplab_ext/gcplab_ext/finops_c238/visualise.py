"""Deterministic companion SVG derived from the scenario receipt; no real price data."""
from pathlib import Path
from .run import run
from .economics import business_case
from html import escape

def render():
    result=run(); points=result['capacity']; w=900;h=520
    x=lambda n:100+680*n/40000
    y=lambda c:325-260*c/280000000
    managed=' '.join(f'{x(p["volume"]):.1f},{y(p["managed"]):.1f}' for p in points)
    own=' '.join(f'{x(p["volume"]):.1f},{y(p["self_hosted"]):.1f}' for p in points)
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 520" role="img" aria-label="Illustrative managed and self-hosted cost curves, crossing at 15000 and 30000 tasks; adoption and realisation sensitivity table"><rect width="900" height="520" fill="white"/><g font-family="sans-serif" fill="#17253a" font-size="15"><text x="100" y="28" font-size="22" font-weight="bold">Halcyon: illustrative capacity economics</text>']
    for n in range(0,40001,10000): parts.append(f'<line x1="{x(n)}" y1="65" x2="{x(n)}" y2="325" stroke="#d9e0ea"/><text x="{x(n)}" y="347" text-anchor="middle">{n:,}</text>')
    for c in range(0,280000001,70000000): parts.append(f'<line x1="100" y1="{y(c)}" x2="780" y2="{y(c)}" stroke="#d9e0ea"/><text x="88" y="{y(c)+5}" text-anchor="end">£{c//1000000}</text>')
    parts.extend([f'<polyline points="{managed}" fill="none" stroke="#2463a2" stroke-width="4"/>',f'<polyline points="{own}" fill="none" stroke="#ba681d" stroke-width="4"/>'])
    for n,c in [(15000,90000000),(30000,180000000)]:parts.append(f'<circle cx="{x(n)}" cy="{y(c)}" r="6" fill="#17253a"/><text x="{x(n)+9}" y="{y(c)-10}">{n:,}</text>')
    parts.append('<text x="100" y="373" fill="#2463a2">Managed</text><text x="240" y="373" fill="#ba681d">Self-hosted + overflow</text><text x="780" y="373" text-anchor="end">Tasks per period</text><text x="100" y="403" font-weight="bold">NPV sensitivity (£), fixed assumptions</text>')
    for i,a in enumerate((.3,.6,.8)):
        for j,r in enumerate((.4,.7,.9)):
            val=business_case(100000,a,6,30,r,90000,70000)['npv_3y'];xx=250+j*160;yy=435+i*25
            if i==0:parts.append(f'<text x="{xx}" y="422" text-anchor="middle">Realisation {r:.0%}</text>')
            if j==0:parts.append(f'<text x="100" y="{yy+15}">Adoption {a:.0%}</text>')
            parts.append(f'<rect x="{xx-65}" y="{yy}" width="130" height="22" rx="3" fill="{"#d7e9dc" if val>=0 else "#f6e1d5"}"/><text x="{xx}" y="{yy+16}" text-anchor="middle">{val:,.0f}</text>')
    parts.append('</g></svg>');return ''.join(parts)
if __name__=='__main__':print(render())
