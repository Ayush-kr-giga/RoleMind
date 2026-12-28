"""Reusable visual components for the Streamlit workspace."""
from html import escape
import streamlit as st

def esc(value):
    return escape(str(value or ""), quote=True)

def install_styles():
    st.markdown("""
    <style>
    .rm-brand {display:flex;align-items:center;gap:12px;margin:3px 0 16px}
    .rm-mark {width:38px;height:38px;background:#5951A3;color:white;border-radius:11px;
      display:grid;place-items:center;flex:none}
    .rm-word {font-size:1.35rem;font-weight:750;letter-spacing:-.055em;color:#242632;line-height:1.2}
    .rm-muted {color:#626673;font-size:.88rem;line-height:1.5}
    .rm-kicker {font-size:.72rem;font-weight:700;letter-spacing:.12em;color:#5951A3;text-transform:uppercase}
    .rm-stats {display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:12px;margin:16px 0 24px}
    .rm-stat {background:#fff;border:1px solid #deded9;border-radius:13px;padding:16px 18px}
    .rm-stat b {display:block;font-size:1.65rem;letter-spacing:-.05em;color:#242632;line-height:1.3}
    .rm-stat span {font-size:.82rem;color:#626673}
    .rm-chips {display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
    .rm-chip {display:inline-block;border:1px solid #deded9;background:#f7f7f4;color:#414451;
      border-radius:7px;padding:3px 9px;font-size:.78rem;font-weight:550}
    .rm-good {background:#e9f4ed;color:#286044;border-color:#cce4d5}
    .rm-warn {background:#fff3db;color:#805516;border-color:#eedab0}
    .rm-bad {background:#fbeaea;color:#913a3a;border-color:#efcccc}
    .rm-accent {background:#eeecfb;color:#504692;border-color:#dad5f2}
    .rm-section {margin:16px 0 8px}
    .rm-section h2 {font-size:1.35rem;letter-spacing:-.035em;margin:0;color:#242632}
    .rm-header {margin:0 0 14px}
    .rm-header h1 {font-size:2.15rem;letter-spacing:-.055em;line-height:1.18;margin:0 0 8px;color:#242632}
    .rm-hero {padding:26px 0 12px;max-width:680px}
    .rm-hero h1 {font-size:clamp(2rem,5vw,3.25rem);letter-spacing:-.065em;line-height:1.12;margin:10px 0 14px}
    .rm-score {text-align:right;color:#504692;font-size:1.35rem;font-weight:750;white-space:nowrap}
    .rm-card-title {font-size:1.16rem;font-weight:700;letter-spacing:-.025em;color:#242632}
    .rm-steps {display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 24px}
    .rm-step {padding:5px 10px;border:1px solid #deded9;border-radius:8px;color:#626673;font-size:.8rem}
    .rm-step-current {background:#eeecfb;color:#504692;border-color:#dad5f2;font-weight:650}
    .rm-empty {background:#fff;border:1px solid #deded9;border-radius:14px;padding:20px;margin:12px 0}
    .rm-journey {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;
      max-width:760px;margin:14px 0 20px}
    @media (max-width:480px) {.rm-journey {grid-template-columns:1fr}}
    .rm-journey-item {display:flex;gap:12px;align-items:flex-start;padding:15px;background:#fff;
      border:1px solid #deded9;border-radius:12px}
    .rm-journey-number {display:grid;place-items:center;flex:none;width:29px;height:29px;
      border-radius:8px;background:#eeecfb;color:#504692;font-weight:700;font-size:.8rem}
    .rm-journey-title {font-weight:650;color:#242632;font-size:.94rem;line-height:1.4}
    </style>
    """, unsafe_allow_html=True)

def brand():
    st.markdown("""<div class="rm-brand"><div class="rm-mark">
    <svg width="25" height="25" viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path d="M5 18V6h8c3 0 5 2 5 5s-2 5-5 5H9m4 0 5 4" stroke="white" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
    </svg></div><div><div class="rm-word">RoleMind</div><div class="rm-muted">Your career. Matched intelligently.</div></div></div>""",unsafe_allow_html=True)

def header(title, subtitle, kicker=None):
    st.markdown('<div class="rm-header">' +
        (f'<div class="rm-kicker">{esc(kicker)}</div>' if kicker else '') +
        f'<h1>{esc(title)}</h1><div class="rm-muted">{esc(subtitle)}</div></div>',unsafe_allow_html=True)

def section(title, subtitle=None):
    st.markdown(f'<div class="rm-section"><h2>{esc(title)}</h2>' +
        (f'<div class="rm-muted">{esc(subtitle)}</div>' if subtitle else '') + '</div>',unsafe_allow_html=True)

def stats(items):
    st.markdown('<div class="rm-stats">' + ''.join(
        f'<div class="rm-stat"><b>{esc(value)}</b><span>{esc(label)}</span></div>'
        for label,value in items) + '</div>',unsafe_allow_html=True)

def chips(items, tone=""):
    cls = {"good":"rm-good","warn":"rm-warn","bad":"rm-bad","accent":"rm-accent"}.get(tone,"")
    if items:
        st.markdown('<div class="rm-chips">' + ''.join(
            f'<span class="rm-chip {cls}">{esc(item)}</span>' for item in items) + '</div>',unsafe_allow_html=True)

def empty(title, detail):
    st.markdown(f'<div class="rm-empty"><div class="rm-card-title">{esc(title)}</div><div class="rm-muted">{esc(detail)}</div></div>',unsafe_allow_html=True)

def steps(current):
    labels = ["Welcome","Resume","Review","Preferences"]
    st.markdown('<div class="rm-steps">' + ''.join(
        f'<span class="rm-step {"rm-step-current" if i==current else ""}">{i+1}. {label}</span>'
        for i,label in enumerate(labels)) + '</div>',unsafe_allow_html=True)

def journey(items):
    st.markdown('<div class="rm-journey">' + ''.join(
        f'<div class="rm-journey-item"><span class="rm-journey-number">{i}</span>'
        f'<div><div class="rm-journey-title">{esc(title)}</div>'
        f'<div class="rm-muted">{esc(detail)}</div></div></div>'
        for i,(title,detail) in enumerate(items,1)) + '</div>',unsafe_allow_html=True)

def title_score(title, score=None):
    a,b = st.columns([4,1],vertical_alignment="center")
    a.markdown(f'<div class="rm-card-title">{esc(title)}</div>',unsafe_allow_html=True)
    if score is not None:
        b.markdown(f'<div class="rm-score">{score:.0f}%</div>',unsafe_allow_html=True)
        b.caption("Match")
