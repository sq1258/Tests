# -*- coding: utf-8 -*-
"""
点灯游戏 - Minecraft Edition
双击此程序即可启动游戏，无需安装任何依赖。
"""
import sys
import os
import threading
import webbrowser
import time
import socket
from http.server import HTTPServer, BaseHTTPRequestHandler

# ─────────────────────────────────────────────
# 内嵌 HTML（从 index.html 直接复制，避免外部文件依赖）
# ─────────────────────────────────────────────
HTML_CONTENT = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>⛏ 点灯游戏 · Minecraft Edition</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=VT323&display=swap');
    :root {
      --mc-gold:      #fccd00;
      --mc-gold-dark: #c9a000;
      --mc-gold-glow: #ffe866;
      --mc-white:     #e8e8e8;
      --mc-text:      #ffffff;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background-color: #1a1a2e;
      background-image:
        repeating-linear-gradient(0deg, transparent, transparent 31px, rgba(0,0,0,0.15) 31px, rgba(0,0,0,0.15) 32px),
        repeating-linear-gradient(90deg, transparent, transparent 31px, rgba(0,0,0,0.15) 31px, rgba(0,0,0,0.15) 32px);
      min-height: 100vh;
      font-family: 'VT323', 'Courier New', monospace;
      color: var(--mc-text);
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 20px 10px 40px;
      user-select: none;
    }
    .title-bar { text-align: center; margin-bottom: 18px; }
    .title-bar h1 {
      font-size: 42px; letter-spacing: 3px;
      text-shadow: 3px 3px 0 #4a3800, -1px -1px 0 #000;
      color: var(--mc-gold); line-height: 1.1;
    }
    .title-bar .subtitle { font-size: 18px; color: #aaa; text-shadow: 1px 1px 0 #000; }
    .mc-panel {
      background: #3c3c3c; border: 3px solid;
      border-color: #5a5a5a #1a1a1a #1a1a1a #5a5a5a;
      padding: 16px; margin-bottom: 14px; width: 100%; max-width: 860px;
      box-shadow: inset 0 0 0 1px #2a2a2a, 4px 4px 0 #0a0a0a;
    }
    .mc-panel h2 {
      font-size: 24px; color: var(--mc-gold);
      text-shadow: 2px 2px 0 #4a3800; margin-bottom: 12px;
      border-bottom: 2px solid #555; padding-bottom: 6px;
    }
    .mc-btn {
      display: inline-block; font-family: 'VT323', monospace; font-size: 20px;
      padding: 6px 18px; cursor: pointer; background: #6a6a6a; color: #fff;
      text-shadow: 1px 1px 0 #000; border: 2px solid;
      border-color: #aaa #3a3a3a #3a3a3a #aaa; transition: background 0.08s;
      outline: none; letter-spacing: 1px; box-shadow: inset 0 -2px 0 #3a3a3a;
    }
    .mc-btn:hover { background: #808080; color: var(--mc-gold); }
    .mc-btn:active { background: #555; border-color: #3a3a3a #aaa #aaa #3a3a3a; box-shadow: none; }
    .mc-btn.primary { background: #4a7a30; border-color: #79c051 #2a5015 #2a5015 #79c051; box-shadow: inset 0 -2px 0 #2a5015; }
    .mc-btn.primary:hover { background: #5a9a40; color: #e0ffcc; }
    .mc-btn.danger { background: #7a2020; border-color: #c05151 #4a1010 #4a1010 #c05151; box-shadow: inset 0 -2px 0 #4a1010; }
    .mc-btn.danger:hover { background: #9a3030; color: #ffd0d0; }
    .mc-btn.info { background: #204a7a; border-color: #5180c0 #0f2a4a #0f2a4a #5180c0; box-shadow: inset 0 -2px 0 #0f2a4a; }
    .mc-btn.info:hover { background: #2a6aaa; color: #cce4ff; }
    .mc-btn:disabled { opacity: 0.4; cursor: not-allowed; }
    .controls-row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
    .mc-label { font-size: 20px; color: #ccc; text-shadow: 1px 1px 0 #000; }
    .n-slider-wrapper { display: flex; align-items: center; gap: 8px; }
    input[type=range].mc-range {
      -webkit-appearance: none; width: 160px; height: 14px;
      background: #1a1a1a; border: 2px solid #555; cursor: pointer; outline: none;
    }
    input[type=range].mc-range::-webkit-slider-thumb {
      -webkit-appearance: none; width: 18px; height: 22px;
      background: var(--mc-gold); border: 2px solid #8a6000; cursor: pointer;
    }
    .n-value { font-size: 26px; color: var(--mc-gold); text-shadow: 2px 2px 0 #4a3800; min-width: 28px; text-align: center; }
    .mode-desc { font-size: 16px; color: #999; margin-top: 6px; }
    .main-layout { display: flex; gap: 16px; width: 100%; max-width: 860px; align-items: flex-start; flex-wrap: wrap; }
    .grid-panel { flex: 0 0 auto; }
    .grid-wrapper {
      display: inline-block; padding: 12px; background: #222; border: 3px solid;
      border-color: #555 #1a1a1a #1a1a1a #555; box-shadow: 4px 4px 0 #0a0a0a, inset 0 0 0 2px #111;
    }
    #game-grid { display: grid; gap: 4px; }
    .cell {
      width: 56px; height: 56px; border: 2px solid; cursor: pointer;
      position: relative; transition: transform 0.07s; overflow: hidden;
    }
    .cell::after { content: ''; position: absolute; inset: 0; pointer-events: none; }
    .cell.white {
      background-color: #c8c8c8;
      background-image: radial-gradient(circle at 20% 20%, rgba(255,255,255,0.4) 0%, transparent 40%), radial-gradient(circle at 80% 80%, rgba(0,0,0,0.2) 0%, transparent 40%);
      border-color: #eeeeee #888888 #888888 #eeeeee;
    }
    .cell.white::after {
      background-image: repeating-linear-gradient(45deg, transparent, transparent 6px, rgba(0,0,0,0.04) 6px, rgba(0,0,0,0.04) 7px), repeating-linear-gradient(-45deg, transparent, transparent 6px, rgba(0,0,0,0.04) 6px, rgba(0,0,0,0.04) 7px);
    }
    .cell.gold {
      background-color: var(--mc-gold);
      background-image: radial-gradient(circle at 25% 25%, rgba(255,255,200,0.6) 0%, transparent 50%), radial-gradient(circle at 70% 70%, rgba(160,100,0,0.3) 0%, transparent 40%);
      border-color: var(--mc-gold-glow) #8a6000 #8a6000 var(--mc-gold-glow);
      box-shadow: inset 0 0 12px rgba(255,220,0,0.5), 0 0 8px rgba(255,200,0,0.3);
    }
    .cell.gold::after {
      background-image: repeating-linear-gradient(0deg, transparent, transparent 7px, rgba(180,130,0,0.2) 7px, rgba(180,130,0,0.2) 8px), repeating-linear-gradient(90deg, transparent, transparent 7px, rgba(180,130,0,0.2) 7px, rgba(180,130,0,0.2) 8px);
      animation: gold-shimmer 2s infinite alternate;
    }
    @keyframes gold-shimmer { 0% { opacity: 0.7; } 100% { opacity: 1.0; } }
    .cell.black {
      background-color: #1e1e1e;
      background-image: radial-gradient(circle at 15% 15%, #333 0%, transparent 35%), radial-gradient(circle at 85% 85%, #111 0%, transparent 35%), radial-gradient(circle at 50% 50%, #2a2a2a 0%, transparent 60%);
      border-color: #444 #0a0a0a #0a0a0a #444; cursor: default;
    }
    .cell.black::after { background-image: repeating-linear-gradient(30deg, transparent, transparent 9px, rgba(255,255,255,0.03) 9px, rgba(255,255,255,0.03) 10px); }
    .cell.black .cell-icon { display: none; }
    .cell:hover:not(.black) { transform: scale(1.06); z-index: 10; }
    .cell:active:not(.black) { transform: scale(0.95); }
    body.mode-simulate .cell:not(.black) { cursor: crosshair; }
    body.mode-edit-white .cell, body.mode-edit-gold .cell { cursor: cell; }
    body.mode-edit-black .cell { cursor: not-allowed; }
    .cell-icon { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; font-size: 24px; pointer-events: none; opacity: 0.7; }
    .cell.gold .cell-icon { opacity: 0.85; font-size: 26px; }
    .cell.solve-highlight { outline: 3px solid #ff4444; outline-offset: -3px; z-index: 20; }
    .cell.solve-current { outline: 4px solid #ff0000; outline-offset: -4px; box-shadow: 0 0 16px 4px #ff2200; z-index: 30; }
    .step-badge {
      position: absolute; top: 2px; right: 3px; background: rgba(200,0,0,0.85);
      color: #fff; font-size: 13px; font-family: 'VT323', monospace;
      padding: 0 4px; border-radius: 2px; line-height: 1.4; pointer-events: none; z-index: 25;
    }
    .right-panel { flex: 1 1 280px; min-width: 260px; display: flex; flex-direction: column; gap: 12px; }
    .mode-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
    .mc-btn.mode-btn { font-size: 17px; padding: 5px 8px; text-align: center; }
    .mc-btn.mode-btn.active { background: #4a5a2a; border-color: #99cc66 #2a3a10 #2a3a10 #99cc66; color: #ccff99; }
    #solve-btn { width: 100%; font-size: 26px; padding: 10px; letter-spacing: 2px; }
    #solution-panel { display: none; }
    #solution-log { max-height: 340px; overflow-y: auto; font-size: 16px; line-height: 1.6; color: #ccc; padding-right: 4px; }
    #solution-log::-webkit-scrollbar { width: 8px; }
    #solution-log::-webkit-scrollbar-track { background: #1a1a1a; }
    #solution-log::-webkit-scrollbar-thumb { background: #555; border: 1px solid #333; }
    .log-step { background: #2a2a2a; border-left: 4px solid var(--mc-gold); padding: 6px 8px; margin-bottom: 5px; cursor: pointer; transition: background 0.1s; }
    .log-step:hover { background: #383838; }
    .log-step.active-step { background: #3a3000; border-left-color: #ff4444; color: #fff; }
    .log-step .step-title { color: var(--mc-gold); font-size: 18px; }
    .log-step .step-body { color: #aaa; font-size: 15px; }
    .mini-grid { display: inline-grid; gap: 2px; margin-top: 4px; background: #111; padding: 3px; border: 1px solid #444; }
    .mini-cell { width: 14px; height: 14px; border: 1px solid #333; }
    .mini-cell.gold { background: var(--mc-gold); }
    .mini-cell.white { background: #c8c8c8; }
    .mini-cell.black { background: #1e1e1e; }
    .mini-cell.clicked { outline: 2px solid red; outline-offset: -2px; }
    #status-bar { font-size: 17px; color: #bbb; text-align: center; padding: 6px; background: #1a1a1a; border: 1px solid #333; }
    #status-bar span { color: var(--mc-gold); }
    .footer { margin-top: 24px; font-size: 15px; color: #555; text-align: center; }
    .step-nav { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
    #step-counter { font-size: 20px; color: var(--mc-gold); min-width: 80px; text-align: center; }
    #toast {
      position: fixed; top: 24px; left: 50%; transform: translateX(-50%);
      background: #2a2a2a; color: var(--mc-gold); font-size: 22px; padding: 10px 28px;
      border: 2px solid var(--mc-gold); box-shadow: 4px 4px 0 #000;
      z-index: 9999; pointer-events: none; opacity: 0; transition: opacity 0.3s;
    }
    #toast.show { opacity: 1; }
    @media (max-width: 640px) { .cell { width: 40px; height: 40px; } .cell-icon { font-size: 18px; } }
    @media (max-width: 420px) { .cell { width: 30px; height: 30px; } .cell-icon { font-size: 13px; } }
  </style>
</head>
<body>
<div id="toast"></div>
<div class="title-bar">
  <h1>⛏ 点灯游戏</h1>
  <div class="subtitle">Lights Out · Minecraft Edition</div>
</div>
<div class="mc-panel">
  <h2>⚙ 游戏设置</h2>
  <div class="controls-row">
    <span class="mc-label">棋盘大小 N =</span>
    <div class="n-slider-wrapper">
      <input type="range" class="mc-range" id="n-slider" min="1" max="10" value="5">
      <span class="n-value" id="n-display">5</span>
    </div>
    <button class="mc-btn primary" id="reset-btn">🔄 重置棋盘</button>
    <button class="mc-btn danger"  id="clear-btn">🗑 全部清空</button>
    <button class="mc-btn info"    id="random-btn">🎲 随机生成</button>
  </div>
</div>
<div class="main-layout">
  <div class="grid-panel mc-panel" style="padding:12px;">
    <h2>🗺 棋盘</h2>
    <div class="grid-wrapper"><div id="game-grid"></div></div>
    <div id="status-bar" style="margin-top:8px;">
      金色: <span id="gold-count">0</span> &nbsp;|&nbsp;
      白色: <span id="white-count">0</span> &nbsp;|&nbsp;
      黑色: <span id="black-count">0</span>
    </div>
  </div>
  <div class="right-panel">
    <div class="mc-panel">
      <h2>🖊 操作模式</h2>
      <div class="mode-grid">
        <button class="mc-btn mode-btn active" id="mode-simulate" data-mode="simulate">👆 模拟点击</button>
        <button class="mc-btn mode-btn" id="mode-edit-white" data-mode="edit-white">⬜ 设为白色</button>
        <button class="mc-btn mode-btn" id="mode-edit-gold"  data-mode="edit-gold">🟨 设为金色</button>
        <button class="mc-btn mode-btn" id="mode-edit-black" data-mode="edit-black">⬛ 设为黑色</button>
      </div>
      <div class="mode-desc" id="mode-desc">点击棋盘格子 → 该格与上下左右邻格的颜色在金色/白色间切换</div>
    </div>
    <div class="mc-panel">
      <h2>🔍 求解</h2>
      <div style="margin-bottom:8px; font-size:16px; color:#aaa;">目标：让所有白色格变为金色（黑色格忽略）</div>
      <button class="mc-btn primary" id="solve-btn">⚔ 开始求解</button>
      <div style="margin-top:8px; font-size:16px; color:#888;" id="solve-status"></div>
    </div>
    <div class="mc-panel" id="solution-panel">
      <h2>📜 解题步骤</h2>
      <div class="step-nav" style="margin-bottom:10px;">
        <button class="mc-btn" id="prev-step">◀ 上一步</button>
        <span id="step-counter">0 / 0</span>
        <button class="mc-btn" id="next-step">下一步 ▶</button>
        <button class="mc-btn danger" id="close-solution">✕ 关闭</button>
      </div>
      <div id="solution-log"></div>
    </div>
  </div>
</div>
<div class="footer">⛏ Crafted with JavaScript · 点灯游戏求解器</div>
<script>
const GOLD='gold',WHITE='white',BLACK='black';
let N=5,grid=[],mode='simulate',solution=null,viewStep=-1,solveStates=[];
function initGrid(n){N=n;grid=[];for(let r=0;r<N;r++){grid.push([]);for(let c=0;c<N;c++)grid[r].push(WHITE);}solution=null;viewStep=-1;solveStates=[];renderGrid();updateStatus();hideSolution();}
function renderGrid(){const container=document.getElementById('game-grid');container.style.gridTemplateColumns=`repeat(${N},auto)`;container.innerHTML='';for(let r=0;r<N;r++)for(let c=0;c<N;c++){const cell=document.createElement('div');cell.className=`cell ${grid[r][c]}`;cell.dataset.r=r;cell.dataset.c=c;const icon=document.createElement('span');icon.className='cell-icon';icon.textContent=grid[r][c]===GOLD?'✦':'';cell.appendChild(icon);cell.addEventListener('click',onCellClick);container.appendChild(cell);}updateStatus();}
function getCellEl(r,c){return document.querySelector(`.cell[data-r="${r}"][data-c="${c}"]`);}
function updateStatus(){let g=0,w=0,b=0;for(let r=0;r<N;r++)for(let c=0;c<N;c++){if(grid[r][c]===GOLD)g++;else if(grid[r][c]===WHITE)w++;else b++;}document.getElementById('gold-count').textContent=g;document.getElementById('white-count').textContent=w;document.getElementById('black-count').textContent=b;}
function toggle(r,c){if(grid[r][c]===BLACK)return;grid[r][c]=grid[r][c]===GOLD?WHITE:GOLD;}
function simulateClick(r,c){if(grid[r][c]===BLACK)return;[[r,c],[r-1,c],[r+1,c],[r,c-1],[r,c+1]].forEach(([nr,nc])=>{if(nr>=0&&nr<N&&nc>=0&&nc<N)toggle(nr,nc);});}
function onCellClick(e){const r=parseInt(e.currentTarget.dataset.r),c=parseInt(e.currentTarget.dataset.c);if(mode==='simulate')simulateClick(r,c);else if(mode==='edit-white')grid[r][c]=WHITE;else if(mode==='edit-gold')grid[r][c]=GOLD;else if(mode==='edit-black')grid[r][c]=BLACK;if(mode!=='simulate'||(solution&&viewStep>=0)){clearSolveHighlights();solution=null;viewStep=-1;hideSolution();}renderGrid();updateStatus();checkWin();}
function checkWin(){for(let r=0;r<N;r++)for(let c=0;c<N;c++)if(grid[r][c]===WHITE)return false;if(grid.flat().some(v=>v!==BLACK))showToast('🏆 所有灯已点亮！');return true;}
const modeDescs={simulate:'点击棋盘格子 → 该格与上下左右邻格的颜色在金色/白色间切换','edit-white':'点击棋盘格子 → 将该格设为白色（未点亮状态）','edit-gold':'点击棋盘格子 → 将该格设为金色（已点亮状态）','edit-black':'点击棋盘格子 → 将该格设为黑色（不可用/障碍）'};
document.querySelectorAll('.mode-btn').forEach(btn=>{btn.addEventListener('click',()=>{mode=btn.dataset.mode;document.querySelectorAll('.mode-btn').forEach(b=>b.classList.remove('active'));btn.classList.add('active');document.getElementById('mode-desc').textContent=modeDescs[mode];document.body.className=`mode-${mode}`;});});
function solve(boardGrid,n){const cells=[],cellIdx={};for(let r=0;r<n;r++)for(let c=0;c<n;c++)if(boardGrid[r][c]!==BLACK){cellIdx[`${r},${c}`]=cells.length;cells.push([r,c]);}const m=cells.length;if(m===0)return[];const A=[];for(let i=0;i<m;i++){const row=new Uint8Array(m+1);const[ri,ci]=cells[i];row[m]=boardGrid[ri][ci]===WHITE?1:0;A.push(row);}for(let j=0;j<m;j++){const[rj,cj]=cells[j];[[rj,cj],[rj-1,cj],[rj+1,cj],[rj,cj-1],[rj,cj+1]].forEach(([ra,ca])=>{const key=`${ra},${ca}`;if(key in cellIdx)A[cellIdx[key]][j]=1;});}const pivotCol=new Array(m).fill(-1),pivotRow=new Array(m).fill(-1);let rank=0;for(let col=0;col<m&&rank<m;col++){let found=-1;for(let r2=rank;r2<m;r2++){if(A[r2][col]===1){found=r2;break;}}if(found===-1)continue;[A[rank],A[found]]=[A[found],A[rank]];pivotCol[rank]=col;pivotRow[col]=rank;for(let r2=0;r2<m;r2++){if(r2!==rank&&A[r2][col]===1)for(let k=0;k<=m;k++)A[r2][k]^=A[rank][k];}rank++;}const freeVars=[];for(let col=0;col<m;col++)if(pivotRow[col]===-1)freeVars.push(col);let bestSolution=null,bestCount=Infinity;const numFree=freeVars.length,enumLimit=Math.min(1<<numFree,1<<20);for(let mask=0;mask<enumLimit;mask++){const x=new Uint8Array(m);for(let fi=0;fi<numFree;fi++)x[freeVars[fi]]=(mask>>fi)&1;for(let pr=rank-1;pr>=0;pr--){const col=pivotCol[pr];let val=A[pr][m];for(let k=col+1;k<m;k++)val^=A[pr][k]*x[k];x[col]=val&1;}let consistent=true;for(let r2=rank;r2<m;r2++){let lhs=0;for(let k=0;k<m;k++)lhs^=A[r2][k]*x[k];if(lhs!==A[r2][m]){consistent=false;break;}}if(!consistent)continue;let cnt=0;for(let i=0;i<m;i++)cnt+=x[i];if(cnt<bestCount){bestCount=cnt;bestSolution=x.slice();}}if(!bestSolution)return null;const result=[];for(let i=0;i<m;i++)if(bestSolution[i]===1)result.push(cells[i]);return result;}
function deepCopyGrid(g){return g.map(row=>row.slice());}
function applyClickToGrid(g,r,c){const n=g.length;[[r,c],[r-1,c],[r+1,c],[r,c-1],[r,c+1]].forEach(([nr,nc])=>{if(nr>=0&&nr<n&&nc>=0&&nc<n&&g[nr][nc]!==BLACK)g[nr][nc]=g[nr][nc]===GOLD?WHITE:GOLD;});}
document.getElementById('solve-btn').addEventListener('click',()=>{const statusEl=document.getElementById('solve-status');if(!grid.flat().some(v=>v===WHITE)){showToast('🏆 棋盘已全部点亮，无需求解！');return;}statusEl.textContent='⏳ 正在求解...';document.getElementById('solve-btn').disabled=true;setTimeout(()=>{const startTime=Date.now(),result=solve(grid,N),elapsed=Date.now()-startTime;document.getElementById('solve-btn').disabled=false;if(result===null){statusEl.innerHTML='<span style="color:#cc4444">✗ 该状态无解</span>';showToast('❌ 此局面无解！');return;}if(result.length===0){statusEl.innerHTML='<span style="color:#55aa44">✓ 已全部点亮，无需任何点击！</span>';showToast('🏆 无需点击，已全亮！');return;}statusEl.innerHTML=`<span style="color:#fccd00">✓ 找到最优解：需点击 <b>${result.length}</b> 次（耗时 ${elapsed}ms）</span>`;solution=result;solveStates=[];let tempGrid=deepCopyGrid(grid);solveStates.push({grid:deepCopyGrid(tempGrid),click:null});for(const[r,c]of result){applyClickToGrid(tempGrid,r,c);solveStates.push({grid:deepCopyGrid(tempGrid),click:[r,c]});}viewStep=0;renderSolutionLog();showSolution();highlightSolveStep(0);},30);});
function renderSolutionLog(){const log=document.getElementById('solution-log');log.innerHTML='';const d0=document.createElement('div');d0.className='log-step active-step';d0.dataset.step=0;d0.innerHTML=`<div class="step-title">📍 初始状态</div><div class="step-body">共需点击 ${solution.length} 次</div>`;d0.appendChild(makeMiniGrid(solveStates[0].grid,null));d0.addEventListener('click',()=>goToStep(0));log.appendChild(d0);for(let i=0;i<solution.length;i++){const[r,c]=solution[i];const div=document.createElement('div');div.className='log-step';div.dataset.step=i+1;div.innerHTML=`<div class="step-title">第 ${i+1} 步 / 共 ${solution.length} 步</div><div class="step-body">点击 行${r+1} 列${c+1}（第 ${r*N+c+1} 格）</div>`;div.appendChild(makeMiniGrid(solveStates[i+1].grid,[r,c]));div.addEventListener('click',()=>goToStep(i+1));log.appendChild(div);}updateStepCounter();}
function makeMiniGrid(g,clickedRC){const w=document.createElement('div');w.className='mini-grid';w.style.gridTemplateColumns=`repeat(${N},auto)`;for(let r=0;r<N;r++)for(let c=0;c<N;c++){const cell=document.createElement('div');cell.className=`mini-cell ${g[r][c]}`;if(clickedRC&&clickedRC[0]===r&&clickedRC[1]===c)cell.classList.add('clicked');w.appendChild(cell);}return w;}
function goToStep(step){viewStep=step;grid=deepCopyGrid(solveStates[step].grid);renderGrid();updateStatus();highlightSolveStep(step);updateStepCounter();document.querySelectorAll('.log-step').forEach(el=>el.classList.toggle('active-step',parseInt(el.dataset.step)===step));const active=document.querySelector('.log-step.active-step');if(active)active.scrollIntoView({block:'nearest',behavior:'smooth'});}
function highlightSolveStep(step){clearSolveHighlights();if(solution){for(let i=step;i<solution.length;i++){const[r,c]=solution[i];const cell=getCellEl(r,c);if(!cell)continue;cell.classList.add(i===step?'solve-current':'solve-highlight');const badge=document.createElement('span');badge.className='step-badge';badge.textContent=i+1;cell.appendChild(badge);}}}
function clearSolveHighlights(){document.querySelectorAll('.solve-highlight,.solve-current').forEach(el=>el.classList.remove('solve-highlight','solve-current'));document.querySelectorAll('.step-badge').forEach(el=>el.remove());}
function updateStepCounter(){document.getElementById('step-counter').textContent=`步骤 ${viewStep} / ${solution?solution.length:0}`;}
document.getElementById('prev-step').addEventListener('click',()=>{if(viewStep>0)goToStep(viewStep-1);});
document.getElementById('next-step').addEventListener('click',()=>{if(solution&&viewStep<solution.length)goToStep(viewStep+1);});
document.getElementById('close-solution').addEventListener('click',()=>{clearSolveHighlights();solution=null;viewStep=-1;hideSolution();if(solveStates.length>0){grid=deepCopyGrid(solveStates[0].grid);renderGrid();updateStatus();}});
function showSolution(){document.getElementById('solution-panel').style.display='block';}
function hideSolution(){document.getElementById('solution-panel').style.display='none';}
const nSlider=document.getElementById('n-slider'),nDisplay=document.getElementById('n-display');
nSlider.addEventListener('input',()=>nDisplay.textContent=nSlider.value);
nSlider.addEventListener('change',()=>initGrid(parseInt(nSlider.value)));
document.getElementById('reset-btn').addEventListener('click',()=>{initGrid(N);showToast('🔄 棋盘已重置');});
document.getElementById('clear-btn').addEventListener('click',()=>{for(let r=0;r<N;r++)for(let c=0;c<N;c++)if(grid[r][c]!==BLACK)grid[r][c]=WHITE;solution=null;viewStep=-1;solveStates=[];clearSolveHighlights();renderGrid();updateStatus();hideSolution();showToast('🗑 已全部重置为白色');});
document.getElementById('random-btn').addEventListener('click',()=>{for(let r=0;r<N;r++)for(let c=0;c<N;c++)grid[r][c]=Math.random()<0.12?BLACK:GOLD;const clicks=Math.floor(N*N*0.35)+2;for(let i=0;i<clicks;i++){const r=Math.floor(Math.random()*N),c=Math.floor(Math.random()*N);if(grid[r][c]!==BLACK)simulateClick(r,c);}solution=null;viewStep=-1;solveStates=[];clearSolveHighlights();renderGrid();updateStatus();hideSolution();showToast('🎲 随机谜题已生成');});
let toastTimer=null;
function showToast(msg){const t=document.getElementById('toast');t.textContent=msg;t.classList.add('show');if(toastTimer)clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove('show'),2400);}
initGrid(5);document.body.className='mode-simulate';
</script>
</body>
</html>"""

# ─────────────────────────────────────────────
# HTTP 请求处理器
# ─────────────────────────────────────────────
class GameHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(HTML_CONTENT.encode('utf-8'))))
        self.end_headers()
        self.wfile.write(HTML_CONTENT.encode('utf-8'))

    def log_message(self, format, *args):
        pass  # 静默日志，不打印到控制台

# ─────────────────────────────────────────────
# 查找可用端口
# ─────────────────────────────────────────────
def find_free_port(start=8765, end=8800):
    for port in range(start, end):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    return start  # 回退

# ─────────────────────────────────────────────
# 主程序
# ─────────────────────────────────────────────
def main():
    port = find_free_port()
    server = HTTPServer(('127.0.0.1', port), GameHandler)
    url = f'http://127.0.0.1:{port}'

    # 后台线程运行服务器
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    # 等待服务器就绪后打开浏览器
    time.sleep(0.4)
    webbrowser.open(url)

    print(f'⛏ 点灯游戏已启动：{url}')
    print('关闭此窗口即可退出游戏')

    try:
        # 主线程保持阻塞，直到用户关闭窗口
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()

if __name__ == '__main__':
    main()
