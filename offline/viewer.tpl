<!doctype html>
<html lang="pt-BR"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-src https://www.youtube-nocookie.com https://www.youtube.com; base-uri 'none'; form-action 'none'">
<title>Seleção de vídeos</title>
<style>
*{box-sizing:border-box}
body{margin:0;color:var(--foreground);font:14px/1.4 var(--font-sans)}
[hidden]{display:none!important}
button,select,input,textarea{font:inherit;font-size:13px;min-width:0;max-width:100%;color:inherit;background-color:var(--card);border:1px solid var(--border);border-radius:8px;padding:7px 10px;min-height:33px}
button,select,summary{cursor:pointer}
button{font-weight:550}
button:not(:disabled):hover,select:hover{background-color:var(--muted)}
input:focus,select:focus,button:focus-visible,textarea:focus{outline:2px solid var(--ring);outline-offset:1px}
button:disabled{opacity:.43;cursor:default}
a,.text,.ok,.accent{color:var(--chart-1)}
a{text-decoration:underline;text-underline-offset:3px;text-decoration-color:color-mix(in srgb,currentColor 50%,transparent)}
a:hover{text-decoration-color:currentColor}
p{margin:0}
.line,.tools,.watch,.edit,.part{display:flex;flex-wrap:wrap;align-items:center;gap:7px}
.line{justify-content:space-between}
.small,.meta,.details,.origin,.albumMsg,summary,.hint{font-size:12px;color:var(--muted-foreground)}
#store{font-size:12px;color:var(--muted-foreground)}
#stats{font-size:13px;font-weight:600;font-variant-numeric:tabular-nums}
#bar{margin:11px 0 9px}
#bar input{flex:1;min-width:144px}
#bar select{max-width:190px}
#players[aria-pressed=true],.primary,button.play{background:var(--primary);color:var(--primary-foreground);border-color:transparent}
.primary:not(:disabled):hover,button.play:hover{background:color-mix(in srgb,var(--primary) 90%,var(--foreground))}
#list{max-height:476px;overflow:auto;scrollbar-gutter:stable;overscroll-behavior:contain;border-block:1px solid var(--border)}
article{display:grid;grid-template-columns:28px minmax(0,1fr) 184px;gap:10px;align-items:start;padding:15px 4px 14px 2px;overflow-wrap:anywhere}
article+article{border-top:1px solid var(--border)}
article[data-choice=guardar] .index,.albumMsg.fresh{color:var(--chart-1);font-weight:650}
article[data-choice=pular] .title{color:var(--muted-foreground)}
.index{font-size:13px;color:var(--muted-foreground);font-variant-numeric:tabular-nums;margin-top:2px}
.title,.text{border:none;background:none;font-size:inherit;min-height:0;padding:0;border-radius:4px;text-align:left}
.title{font-size:15px;line-height:1.35;font-weight:625;letter-spacing:-.012em;overflow-wrap:anywhere}
.pen{vertical-align:-1px;margin-left:6px;color:var(--muted-foreground)}
.title:hover .pen{color:var(--chart-1)}
.edit input{flex:1;min-width:130px;font-size:15px}
.edit button{padding:5px 8px}
.origin,.meta,.details,.albumMsg{margin-top:4px}
.meta{font-variant-numeric:tabular-nums}
.stamp,.whenedit,.dateoptions,.spot{display:flex;flex-wrap:wrap;gap:5px 9px;align-items:center;font-size:12px;margin-top:6px}
.stamp .when,.spot{font-size:13px;font-weight:600;font-variant-numeric:tabular-nums}
.when svg,.spot svg,.picker svg{vertical-align:-2px;margin-right:5px}
.whenedit{margin:9px 0 5px;gap:6px}
.whenedit button,.whenedit input{min-height:32px;padding:5px 8px}
.whenedit .dateText{width:112px;font-variant-numeric:tabular-nums}
.whenedit .picker{display:grid;place-items:center;position:relative;width:34px;height:33px;border:1px solid var(--border);border-radius:8px;overflow:hidden;cursor:pointer}
.picker svg{margin:0}
.picker:focus-within{outline:2px solid var(--ring)}
.picker input{cursor:pointer;position:absolute;inset:0;opacity:0;width:100%;height:100%;padding:0}
.picker input::-webkit-calendar-picker-indicator{position:absolute;inset:0;width:100%;height:100%;cursor:pointer;margin:0;padding:0}
.whenedit .dateoptions,.whenedit .dateerror{flex-basis:100%;margin:0}
.dateoptions .text{padding:0;min-height:24px;font-weight:500}
.dateerror{color:var(--destructive)}
.dateinfo,.datewarn{margin-top:3px}
.spot .small{font-weight:400}
.datewarn{font-weight:560}
.watch{gap:5px 14px;font-size:13px;margin-top:9px}
.watch .text{font-weight:500;color:var(--muted-foreground)}
.watch button.play{font-size:12px;padding:5px 10px;min-height:29px}
details{margin-top:7px}summary{width:fit-content}code{font:12px var(--font-mono);overflow-wrap:anywhere}
.choose{width:100%;display:grid;gap:7px;min-width:0}
.choose select,.choose input,.choose textarea{width:100%}
.choose label{display:block;font-size:12px;font-weight:600;margin-bottom:4px}
.pick{margin-bottom:5px}
textarea{resize:vertical;display:block;line-height:1.45}
.description{white-space:pre-wrap;color:var(--foreground);font-size:13px;margin-top:3px}
#empty{padding:24px 0;text-align:center}
.hint{line-height:1.55;margin:9px 0}
footer{margin:10px 0 2px}
#msg{color:var(--chart-1);font-size:13px}
#manual textarea{width:100%;margin:5px 0}
#stage{max-width:840px;margin:12px auto 0}
iframe{display:block;width:100%;aspect-ratio:16/9;min-height:200px;border:0;border-radius:var(--radius)}
#screen{margin-bottom:10px}
#screen article{border-bottom:1px solid var(--border)}
#position{margin-left:auto}
#fileTip{margin:8px 0}
@media(max-width:610px){
 #bar input{flex:1 1 100%}#bar select{flex:1;max-width:100%;width:0}
 article{grid-template-columns:22px minmax(0,1fr);gap:9px}
 .choose{grid-column:2;display:flex;flex-wrap:wrap;align-items:flex-start;gap:7px}
 .choose>select{width:111px}
 .album{flex:1 1 142px;min-width:0}
 .extra{flex:1 1 100%;width:100%}
 #list{max-height:432px;scrollbar-gutter:auto}
 #position{font-size:12px}#screen .tools{gap:5px}
 .watch{gap:7px 10px}
}

:root{--background:#f8faf9;--foreground:#1c3531;--card:#fff;--muted:#e7efec;--muted-foreground:#506663;--border:#cfdbd8;--primary:#096556;--primary-foreground:white;--chart-1:#07685a;--ring:#4da190;--font-sans:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;--font-mono:ui-monospace,monospace;--radius:10px}
body{background:var(--background);font-size:15px}
main{max-width:1120px;padding:24px 32px;margin:auto}
header{margin-bottom:17px;color:var(--muted-foreground);font-size:14px}
header p{color:var(--chart-1);font-size:11px;letter-spacing:.12em;font-weight:650}
h1{margin:4px 0 5px;color:var(--foreground);font-size:31px;line-height:1.1;letter-spacing:-.035em}
#list{max-height:max(310px,calc(100dvh - 370px));background:var(--card);border:1px solid var(--border);border-radius:12px;padding:0 14px}
article{padding:17px 6px;grid-template-columns:34px minmax(0,1fr) minmax(218px,27%);gap:12px}
.title{font-size:17px}
.meta,.small,.hint,.description,.origin,#store,summary{font-size:13px}
button,input,select,textarea,.watch,#stats{font-size:14px}
#stage{max-width:min(800px,max(360px,calc((100dvh - 430px) * 16/9)))}
#screen:not([hidden])~footer{margin-top:20px}
main:has(#screen:not([hidden])) header{display:none}
@media(max-width:700px){main{padding:16px 12px}#list{padding:0 8px}article{grid-template-columns:22px minmax(0,1fr)}.choose{grid-column:2}.title{font-size:15px}}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--background:#121c1b;--foreground:#e8f3ef;--card:#192725;--muted:#263c37;--muted-foreground:#b2c3bd;--chart-1:#87dcc4;--border:#374e49;--primary:#9be3d2;--primary-foreground:#082e24}}

</style></head>
<body><main>
<header><p>GOOGLE TAKEOUT</p><h1>Vídeos do YouTube</h1></header>
<section id="browse">
<div class="line"><span id="stats"></span><button type="button" id="players" aria-pressed="false">▶ Com player</button></div>
<div class="tools" id="bar">
<input type="search" placeholder="Buscar nome, álbum, data, lugar ou nº" aria-label="Pesquisar vídeos" id="q">
<select id="show" aria-label="Filtrar vídeos"><option value="">Todos os vídeos</option><option value="pendente">Pendentes</option><option value="guardar">Guardar</option><option value="pular">Pular</option><option value="rename">Renomeados</option><option value="Privado">Privados</option><option value="Não listado">Não listados</option><option value="Público">Públicos</option><option value="prev">Já no álbum</option><option value="rest">Sem cópia identificada</option></select>
<select id="sort" aria-label="Ordenar vídeos"><option value="number">Ordem do ZIP</option><option value="name">Por nome</option><option value="taken">Por data para o Fotos</option><option value="date">Por data de envio</option><option value="size">Maiores primeiro</option></select>
</div>
<p class="hint">Clique no título ou na data para editar. Em <b>Guardar</b>, escolha um álbum ou digite um novo nome. <span id="gps"></span></p>
<p id="fileTip" class="small" hidden>Os links abrem no navegador. O aplicativo para macOS também oferece o player integrado. Cada versão mantém seu próprio rascunho.</p>
<div id="list" tabindex="0" aria-label="Vídeos do inventário"></div>
<p id="empty" hidden>Nenhum vídeo encontrado. <button class="text" id="clear">Limpar filtros</button></p>
</section>
<section id="screen" hidden>
<div class="tools"><button id="back">← Lista</button><button id="prev">Anterior</button><button id="next">Próximo →</button><span class="small" id="position"></span></div>
<div id="stage"></div><div id="current"></div>
<p class="small">Se o player não abrir, use o link do YouTube ou copie o endereço para o Chrome.</p>
</section>
<footer>
<div class="line"><div class="tools"><button id="copy">Copiar escolhas</button><button id="save" class="primary">Salvar decisões</button></div><span id="store"></span></div>
<p id="msg" role="status"></p><p class="hint" id="missing" hidden></p>
<div id="manual" hidden><textarea rows="3" readonly aria-label="Texto para copiar"></textarea><button class="text">Fechar</button></div>
<p class="hint">Para os privados, abra o YouTube com a conta que publicou o vídeo. “Novo” vale para esta lista. As sugestões vêm só de nomes digitados aqui. Salvar registra as escolhas, sem enviar nem apagar vídeos.</p>
</footer>
</main>
<script>
'use strict';
const {raw,ref,part}=@@DATA@@;
@@JS@@
</script></body></html>
