import cv2, glob, base64, numpy as np
T='experiments/11_two_turn/'; OUT='scratch/report/index.html'
def b64(im,w=520,q=80):
    h=int(im.shape[0]*w/im.shape[1]); im=cv2.resize(im,(w,h),interpolation=cv2.INTER_AREA)
    return 'data:image/jpeg;base64,'+base64.b64encode(cv2.imencode('.jpg',im,[1,q])[1]).decode()
def last(p):
    c=cv2.VideoCapture(p); f=None
    while True:
        ok,g=c.read()
        if not ok: break
        f=g
    return f
def vid(n,t): 
    g=[x for x in glob.glob(T+f'gf_outputs/*_{n}_{t}__*seed_0.mp4') if 'control' not in x and 'with-prompt' not in x]; return g[0]
def orig(n): return cv2.imread(glob.glob(f'experiments/10_baseline/gf_outputs/*__{n}__*seed_0-image_condition.png')[0])
ROWS=[('直接接續','gray',['t2','t3','t4F','t5F']),('只有第一層','red',['t2L1','t3L1','t4L1F','t5L1F']),('第一層＋斑塊修正','green',['t2L1c','t3C','t4C','t5C'])]
CMD={'ballthendominos':['球桿把白球往右推','紅球往左滾','白球往左滾','推倒剩下的骨牌'],'cantaloupes':['瓜往左滾','右邊的瓜往左滾','左邊的瓜往右滾','砧板往右滑']}
def grid(n):
    h='<div class="scroll"><table class="grid"><thead><tr><th></th>'+''.join(f'<th>第 {i+2} 回合<span>{c}</span></th>' for i,c in enumerate(CMD[n]))+'</tr></thead><tbody>'
    for name,c,tags in ROWS:
        h+=f'<tr><th class="lab {c}">{name}</th>'+''.join(f'<td><img src="{b64(last(vid(n,t)),360,78)}" alt="{name} 第 {i+2} 回合結束的畫面"></td>' for i,t in enumerate(tags))+'</tr>'
    return h+'</tbody></table></div>'
def fig(im,cap,c='',w=640): return f'<figure><img src="{b64(im,w)}" alt="{cap}"><figcaption class="{c}">{cap}</figcaption></figure>'
B='ballthendominos'; C='cantaloupes'
html=f'''<title>多回合 Goal Force 報告</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700&display=swap">
<style>
/* 版面：單欄報告，圖片對照用橫向可捲動的表格；灰=原本做法、紅=有問題、綠=我們的做法 */
:root{{--bg:#F6F7F5;--card:#FFFFFF;--fg:#16212B;--mut:#56636E;--line:#D5DAD6;--green:#1B7F45;--red:#B03A30;--gray:#69727A;--font:'Noto Sans TC','PingFang TC','Microsoft JhengHei',sans-serif}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#12181D;--card:#1A2229;--fg:#E8ECEA;--mut:#A3AFB7;--line:#2E3941;--green:#5CC98A;--red:#EC8177;--gray:#98A2AA;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#12181D;--card:#1A2229;--fg:#E8ECEA;--mut:#A3AFB7;--line:#2E3941;--green:#5CC98A;--red:#EC8177;--gray:#98A2AA;color-scheme:dark}}
body{{background:var(--bg);color:var(--fg);font-family:var(--font);font-size:16px;line-height:1.75;padding-block:40px 80px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}}
main{{max-width:1040px;margin:0 auto;display:flex;flex-direction:column;gap:44px}}
section{{display:flex;flex-direction:column;gap:16px;min-width:0}}
h1{{font-size:clamp(28px,4.5vw,40px);line-height:1.25;margin:0;text-wrap:balance}}
h2{{font-size:24px;line-height:1.35;margin:0;padding-top:20px;border-top:2px solid var(--line);text-wrap:balance}}
h3{{font-size:18px;margin:0}}
p,ul{{margin:0;max-width:44em}} ul{{padding-left:1.3em}} li+li{{margin-top:4px}}
.eyebrow{{font-size:13px;font-weight:700;letter-spacing:.12em;color:var(--green)}}
.lead{{font-size:18px;color:var(--mut)}}
.g{{color:var(--green);font-weight:700}} .r{{color:var(--red);font-weight:700}} .m{{color:var(--mut)}}
.figs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}}
figure{{margin:0;display:flex;flex-direction:column;gap:8px;min-width:0}}
figure img,.grid img{{width:100%;border-radius:6px;display:block}}
figcaption{{font-size:14px;font-weight:700;color:var(--gray)}} figcaption.green{{color:var(--green)}} figcaption.red{{color:var(--red)}}
.steps{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}
.step{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px 20px;display:flex;flex-direction:column;gap:6px}}
.step p{{font-size:15px;color:var(--mut)}}
.scroll{{overflow-x:auto}}
table{{border-collapse:collapse;font-variant-numeric:tabular-nums}}
.grid{{min-width:760px;width:100%}} .grid td{{padding:4px}} .grid thead th{{font-size:14px;padding:4px;text-align:left;vertical-align:bottom}} .grid thead span{{display:block;font-weight:400;color:var(--mut);font-size:13px}}
.grid .lab{{font-size:14px;text-align:left;padding-right:10px;width:6.5em;line-height:1.4}} .lab.gray{{color:var(--gray)}} .lab.red{{color:var(--red)}} .lab.green{{color:var(--green)}}
.num{{min-width:520px}} .num th,.num td{{padding:8px 14px;border-bottom:1px solid var(--line);text-align:left;font-size:15px}} .num td.n{{text-align:right}}
.note{{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--red);border-radius:6px;padding:14px 18px}}
</style>
<main>
<section>
<p class="eyebrow">CVPDL 期末專題</p>
<h1>多回合 Goal Force：不重新訓練，讓連續下指令的畫面不走樣</h1>
<p class="lead">Goal Force（Wan2.2 影片生成＋ControlNet）可以對一張圖下「推這個物體」的指令。把上一段影片的最後一幀當下一回合的起點連續下指令，畫面會一回合一回合變糟。我們在回合之間加入不需要訓練的修正，讓五回合後的畫面仍然乾淨。</p>
<div class="figs">
{fig(orig(B),'原始圖')}
{fig(last(vid(B,'t5F')),'直接接續，第 5 回合結束：整張起雜點','red')}
{fig(last(vid(B,'t5C')),'我們的方法，第 5 回合結束','green')}
</div>
</section>

<section>
<h2>我們的貢獻</h2>
<div class="steps">
<div class="step"><h3>一、沒動的背景不再累積走樣</h3><p>第一層把沒動的區域換回原圖。第 3、4 回合 24 組（4 個場景 × 3 個 seed）背景走樣全部降低；第 5 回合撞球從 12.9 降到 4.8，哈密瓜從 14.6 降到 2.7。</p></div>
<div class="step"><h3>二、動過的區域不留殘影</h3><p>斑塊修正只保留物體、其餘補回背景。撞球桌布上逐回合累積的斑塊消失，哈密瓜的背景走樣再從 2.7 降到 1.5。</p></div>
<div class="step"><h3>三、連續五回合的完整示範</h3><p>同樣五個指令、同一個 seed，三種做法都能執行指令，只有我們的畫面到第 5 回合還和原始圖一樣乾淨。</p></div>
</div>
<p>三項都是回合之間的後處理，不改模型、不需要訓練。</p>
</section>

<section>
<h2>方法：在回合之間修下一回合的起始圖</h2>
<p>記住最原始的那張圖。每一回合結束後，用它修正下一回合的起點，模型本身完全不動。</p>
<div class="steps">
<div class="step"><h3>第一層　還原沒動的區域</h3><p>比對這一回合的影片，找出沒有動過的區域，直接換回原始圖的像素。只有動過的地方沿用生成結果。</p></div>
<div class="step"><h3>斑塊修正　清掉動過區域的殘影</h3><p>動過的區域裡，先用周圍像素補出「沒有物體的背景」，再和生成畫面比。差很多的才是物體，其餘換回乾淨背景。</p></div>
<div class="step"><h3>第二層　移除多出來的東西</h3><p>用 SAM2 從原圖建立物體清單並逐幀追蹤，清單以外憑空冒出來的東西在下一回合前移掉。目前只在哈密瓜場景證實有用。</p></div>
</div>
<p>下面兩張是撞球第 5 回合的起始圖。只有第一層時，球滾過、骨牌倒過的地方累積了大片斑塊；加上斑塊修正後桌布是乾淨的。</p>
<div class="figs">
{fig(cv2.imread(T+'inputs/images/ballthendominos_t5L1.png'),'只有第一層：桌布留下斑塊','red')}
{fig(cv2.imread(T+'inputs/images/ballthendominos_t5C.png'),'第一層＋斑塊修正：桌布乾淨','green')}
</div>
</section>

<section>
<h2>結果：撞球，連續五回合</h2>
<p>三種做法用同樣的指令、同一個 seed。每格是該回合結束時的畫面。三版的指令都有執行，差別在畫面：直接接續越來越花，只有第一層的桌布斑塊越積越多，加了斑塊修正的到最後都乾淨。</p>
{grid(B)}
<p>我們的版本五個指令都照做：球桿推白球、紅球往左、白球往左、推倒骨牌，桌布、沙發、桌邊到最後都和原始圖一樣清楚。直接接續版的紅球從第 4 回合起位置跑掉，骨牌牌面出現紅點。</p>
</section>

<section>
<h2>數字：背景走樣程度</h2>
<p>量法是每回合最後一幀和原始圖在「沒動過的區域」的平均像素差，越低越好。</p>
<div class="scroll"><table class="num">
<thead><tr><th>場景（第 5 回合結束）</th><th>直接接續</th><th>只有第一層</th><th>第一層＋斑塊修正</th></tr></thead>
<tbody>
<tr><td>撞球</td><td class="n">12.87</td><td class="n">4.76</td><td class="n">4.83</td></tr>
<tr><td>哈密瓜</td><td class="n">14.64</td><td class="n">2.65</td><td class="n">1.46</td></tr>
</tbody>
<thead><tr><th>新場景（第 2 回合結束）</th><th>直接接續</th><th>只有第一層</th><th></th></tr></thead>
<tbody>
<tr><td>單擺</td><td class="n">7.23</td><td class="n">2.52</td><td></td></tr>
<tr><td>玩具車</td><td class="n">6.85</td><td class="n">5.72</td><td></td></tr>
</tbody></table></div>
<ul>
<li>這個數字只量沒動過的區域，所以撞球的第一層和加斑塊修正幾乎一樣。斑塊修正改善的是動過的區域，要看上面的畫面。</li>
<li>較早的實驗裡，第 3、4 回合共 24 組（4 個場景 × 3 個 seed）第一層的背景走樣全部低於直接接續。</li>
</ul>
</section>

<section>
<h2>限制</h2>
<ul>
<li><b>修的是畫面，不是物體。</b>物體變形、穿模是生成模型本身的錯誤，這個方法擋不住。</li>
<li><b>適合平滑背景。</b>桌布、桌面效果最好；沙地、地圖這類細紋理背景幫助有限。</li>
<li><b>示範規模小。</b>五回合對照目前每個場景 1 個 seed。</li>
</ul>
<p class="m">五回合對照影片在專案的 review/videos/ 資料夾：ballthendominos_5turns_3col_h264.mp4。</p>
</section>
</main>
'''
open(OUT,'w').write(html); print(len(html)//1024,'KB')
