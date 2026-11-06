// Generated from the approved final HTML. Edit the source or generator, not this file.
export function startFinalRuntime(environment) {
const {document,window,sessionStorage,localStorage,setTimeout,clearTimeout,setInterval,clearInterval,requestAnimationFrame,cancelAnimationFrame,MutationObserver}=environment;
let AUTH_SEED=[];const AUTH_HOOKS=[];window.AUTH_HOOKS=AUTH_HOOKS;
Object.defineProperties(window,{RECORDS:{get:()=>RECORDS},DEFECTS:{get:()=>DEFECTS}});

(function(){
 const frame=document.getElementById('frame');
 const top=frame.children[0];top.classList.add('topbar');
 top.children[0].outerHTML='<div class="brand"><span>용접 품질 관리</span></div>';
 const workspace=frame.children[1];workspace.classList.add('workspace');
 const nav=workspace.children[0];nav.classList.add('topnav');top.insertBefore(nav,top.children[1]);
 const note=document.createElement('div');note.className='concept-note';note.innerHTML='<strong>디자인 시안 A · Carbon</strong><span>화면 검토용 예시 데이터 · 판정·호출 기록은 이 브라우저에 저장됩니다</span>';frame.insertBefore(note,workspace);
 const result=document.getElementById('viewResult');result.children[0].classList.add('page-heading');
 document.getElementById('viewHistory').children[0].classList.add('page-heading');
 const layout=result.children[1];layout.classList.add('analysis-layout');layout.children[0].classList.add('image-column');layout.children[0].children[0].classList.add('image-stage');
 const right=layout.children[1];right.classList.add('judgment-column');const recent=right.lastElementChild;recent.classList.add('recent-section');result.appendChild(document.getElementById('judgePanel'));result.appendChild(recent);
})();

;

// 검사 건별 데이터 — 최신 3일 31건(확인 필요 큐 포함) + 통계용 과거 이력 245건 = 276건
var DEFECTS = ['스패터','기공','과용입','언더컷','과볼록','오버랩','융합 불량','용락','크레이터 균열'];
var CUT = 80; // 표시 기준 %
var DCODE = {'기공':'C01','스패터':'C02','언더컷':'C03','오버랩':'C04','과볼록':'C05','과용입':'C06','융합 불량':'C07','용락':'C08','크레이터 균열':'C09','작업 누락':'C10','편용접':'C11'};

var RECORDS = environment.api ? environment.api.records : [
  {id:'W-1027', date:'2026-09-07', time:'22:55', line:'B라인', proc:'1', st:'ok',     conf:91, score:0.1, bead:4.1, convex:1.9,
   p:{'융합 불량':40,'크레이터 균열':26,'과용입':18,'스패터':11,'오버랩':4,'과볼록':2,'기공':1,'언더컷':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-1026', date:'2026-09-07', time:'22:16', line:'A라인', proc:'2', st:'ok',     conf:94, score:0.09, bead:3.6, convex:1.9,
   p:{'과볼록':27,'스패터':17,'과용입':10,'융합 불량':8,'오버랩':6,'크레이터 균열':4,'용락':3,'언더컷':1,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-1025', date:'2026-09-07', time:'20:27', line:'A라인', proc:'3', st:'ok',     conf:94, score:0.19, bead:4.0, convex:1.3,
   p:{'과볼록':16,'스패터':13,'용락':10,'과용입':6,'오버랩':3,'언더컷':2,'기공':1,'융합 불량':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1058', date:'2026-09-07', time:'15:23', line:'A라인', proc:'1', st:'ng',     conf:85, score:0.85, bead:3.7, convex:1.5,
   p:{'언더컷':85,'과볼록':82,'기공':30,'스패터':24,'과용입':12,'오버랩':9,'융합 불량':6,'용락':3,'크레이터 균열':2}, notify:true, read:false, memo:null},
  {id:'W-1057', date:'2026-09-07', time:'15:20', line:'B라인', proc:'1', st:'ng',     conf:88, score:0.87, bead:3.5, convex:1.3,
   p:{'기공':88,'스패터':36,'언더컷':15,'과볼록':12,'과용입':9,'오버랩':7,'융합 불량':5,'용락':3,'크레이터 균열':2}, notify:true, read:false, memo:null},
  {id:'W-1056', date:'2026-09-07', time:'15:12', line:'B라인', proc:'1', st:'hold',   conf:89, score:0.82, bead:4.3, convex:2.1,
   p:{'언더컷':89,'스패터':86,'기공':82,'과용입':47,'과볼록':35,'오버랩':27,'융합 불량':20,'용락':9,'크레이터 균열':6}, notify:true, read:true, memo:{judge:'판단 보류', at:'2026-09-07 15:15', by:'20240003 박수진', text:'기준 초과 3건. 상급자 확인 요청, 해당 구간 재촬영 예정.'}},
  {id:'W-1055', date:'2026-09-07', time:'15:04', line:'A라인', proc:'2', st:'hold',   conf:91, score:0.78, bead:4.1, convex:1.9,
   p:{'스패터':91,'기공':84,'과용입':81,'언더컷':42,'과볼록':38,'오버랩':26,'융합 불량':19,'용락':8,'크레이터 균열':5}, notify:true, read:true,
   memo:{judge:'결함', at:'2026-09-07 15:06', text:'토치 각도 틀어져서 스패터 심하게 튐. 각도 재조정하고 가스 유량 18 → 20L/min 올린 뒤 재용접함. 같은 라인 앞 3건도 같이 확인 필요.'}},
  {id:'W-1054', date:'2026-09-07', time:'14:58', line:'B라인', proc:'1', st:'ok',     conf:95, score:0.21, bead:3.1, convex:1.0,
   p:{'기공':21,'스패터':17,'언더컷':10,'과볼록':8,'과용입':6,'오버랩':5,'융합 불량':4,'용락':2,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1053', date:'2026-09-07', time:'14:51', line:'A라인', proc:'1', st:'ng',     conf:91, score:0.88, bead:3.6, convex:1.4,
   p:{'스패터':91,'기공':34,'언더컷':16,'과볼록':12,'과용입':10,'오버랩':7,'융합 불량':5,'용락':3,'크레이터 균열':2}, notify:true, read:false,
   memo:{judge:'결함', at:'2026-09-07 14:56', text:'스패터가 비드 전체에 퍼져 있어 그라인딩으로 제거 후 재용접. 토치 각도 재조정함.'}},
  {id:'W-1052', date:'2026-09-07', time:'14:47', line:'A라인', proc:'3', st:'ok',     conf:97, score:0.16, bead:3.0, convex:0.9,
   p:{'기공':18,'스패터':15,'언더컷':8,'과볼록':6,'과용입':5,'오버랩':4,'융합 불량':3,'용락':2,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1051', date:'2026-09-07', time:'14:42', line:'B라인', proc:'2', st:'ok',     conf:96, score:0.23, bead:3.2, convex:1.0,
   p:{'기공':24,'스패터':16,'언더컷':9,'과볼록':7,'과용입':5,'오버랩':4,'융합 불량':3,'용락':2,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1050', date:'2026-09-07', time:'14:36', line:'B라인', proc:'3', st:'hold',   conf:88, score:0.71, bead:3.9, convex:1.7,
   p:{'기공':88,'과용입':83,'스패터':52,'언더컷':37,'과볼록':29,'오버랩':21,'융합 불량':16,'용락':7,'크레이터 균열':4}, notify:true, read:false,
   memo:{judge:'추가 검사 필요', at:'2026-09-07 14:44', text:'기공과 과용입이 같이 높게 나와 겉으로는 판단이 어려움. 절단면 검사 요청함.'}},
  {id:'W-1024', date:'2026-09-07', time:'14:35', line:'A라인', proc:'1', st:'ok',     conf:96, score:0.07, bead:4.0, convex:1.7,
   p:{'용락':33,'과볼록':20,'과용입':11,'오버랩':9,'크레이터 균열':5,'기공':4,'융합 불량':3,'언더컷':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-1049', date:'2026-09-07', time:'14:30', line:'A라인', proc:'3', st:'ng',     conf:87, score:0.86, bead:3.5, convex:1.4,
   p:{'오버랩':87,'기공':33,'스패터':22,'언더컷':14,'과볼록':11,'과용입':8,'융합 불량':6,'용락':3,'크레이터 균열':2}, notify:true, read:false, memo:null},
  {id:'W-1048', date:'2026-09-07', time:'14:24', line:'B라인', proc:'2', st:'ng',     conf:86, score:0.83, bead:3.4, convex:1.2,
   p:{'융합 불량':86,'기공':37,'스패터':25,'언더컷':13,'과볼록':10,'과용입':8,'오버랩':6,'용락':3,'크레이터 균열':2}, notify:true, read:false, memo:null},
  {id:'W-1047', date:'2026-09-07', time:'14:18', line:'A라인', proc:'2', st:'hold',   conf:85, score:0.74, bead:4.0, convex:1.8,
   p:{'기공':85,'과볼록':83,'스패터':81,'언더컷':40,'과용입':31,'오버랩':22,'융합 불량':17,'용락':7,'크레이터 균열':4}, notify:true, read:true, memo:null,
   confirmed:{by:'20240001 김길동', at:'2026-09-07 14:21'}},
  {id:'W-1046', date:'2026-09-07', time:'14:12', line:'B라인', proc:'1', st:'ng',     conf:89, score:0.85, bead:3.3, convex:1.2,
   p:{'스패터':89,'기공':41,'언더컷':17,'과볼록':12,'과용입':9,'오버랩':7,'융합 불량':5,'용락':3,'크레이터 균열':2}, notify:true, read:true, memo:{judge:'결함', at:'2026-09-07 14:20', by:'20240003 박수진', text:'스패터 89%. 노즐 청소·가스 유량 20L/min 조정.'}},
  {id:'W-1045', date:'2026-09-07', time:'14:05', line:'A라인', proc:'3', st:'hold',   conf:84, score:0.72, bead:3.9, convex:1.7,
   p:{'언더컷':84,'과용입':82,'기공':46,'스패터':35,'과볼록':28,'오버랩':20,'융합 불량':15,'용락':6,'크레이터 균열':4}, notify:true, read:true, memo:{judge:'판단 보류', at:'2026-09-07 14:31', by:'20240002 크리스티나', text:'언더컷·과용입 확률이 비슷해 육안 재확인 필요. 보류로 두고 다음 배치에서 재검사 예정.'},
   confirmed:{by:'20240002 크리스티나', at:'2026-09-07 14:09'}},
  {id:'W-1044', date:'2026-09-07', time:'13:58', line:'B라인', proc:'3', st:'ng',     conf:90, score:0.87, bead:3.6, convex:1.5,
   p:{'과볼록':90,'언더컷':39,'기공':24,'스패터':18,'과용입':11,'오버랩':8,'융합 불량':6,'용락':3,'크레이터 균열':2}, notify:true, read:true,
   memo:{judge:'결함', at:'2026-09-07 14:02', text:'와이어 송급 속도 과다로 비드가 볼록하게 쌓임. 송급 속도 한 단계 낮추고 재용접함.'}},
  {id:'W-1023', date:'2026-09-07', time:'12:39', line:'B라인', proc:'3', st:'ok',     conf:92, score:0.23, bead:3.0, convex:1.0,
   p:{'융합 불량':35,'용락':31,'기공':11,'언더컷':8,'과용입':5,'오버랩':4,'과볼록':2,'스패터':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1022', date:'2026-09-07', time:'09:50', line:'A라인', proc:'3', st:'ok',     conf:89, score:0.09, bead:3.4, convex:1.4,
   p:{'기공':16,'과볼록':14,'과용입':8,'용락':5,'크레이터 균열':3,'융합 불량':1,'오버랩':1,'스패터':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-1021', date:'2026-09-07', time:'06:36', line:'A라인', proc:'2', st:'ok',     conf:93, score:0.22, bead:3.7, convex:0.9,
   p:{'과용입':39,'크레이터 균열':22,'융합 불량':18,'스패터':14,'용락':9,'과볼록':7,'언더컷':4,'기공':3,'오버랩':2}, notify:false, read:true, memo:null},
  {id:'W-1020', date:'2026-09-07', time:'04:32', line:'A라인', proc:'1', st:'ok',     conf:94, score:0.2, bead:3.9, convex:1.4,
   p:{'과용입':33,'스패터':25,'용락':15,'오버랩':9,'융합 불량':5,'과볼록':3,'기공':2,'크레이터 균열':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-1019', date:'2026-09-07', time:'03:56', line:'B라인', proc:'2', st:'ok',     conf:97, score:0.26, bead:3.5, convex:1.2,
   p:{'용락':19,'기공':11,'오버랩':6,'스패터':3,'크레이터 균열':2,'과용입':1,'융합 불량':1,'언더컷':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-1018', date:'2026-09-06', time:'22:25', line:'A라인', proc:'2', st:'ok',     conf:88, score:0.2, bead:3.1, convex:1.3,
   p:{'오버랩':40,'용락':24,'기공':16,'스패터':9,'과볼록':8,'과용입':6,'융합 불량':4,'크레이터 균열':3,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-1017', date:'2026-09-06', time:'20:32', line:'B라인', proc:'2', st:'ok',     conf:93, score:0.14, bead:3.1, convex:1.7,
   p:{'용락':27,'오버랩':18,'기공':8,'언더컷':5,'과용입':3,'과볼록':1,'스패터':1,'크레이터 균열':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-1016', date:'2026-09-06', time:'20:24', line:'A라인', proc:'2', st:'ok',     conf:96, score:0.22, bead:3.4, convex:1.3,
   p:{'과용입':32,'기공':26,'용락':15,'크레이터 균열':8,'스패터':6,'오버랩':4,'언더컷':3,'과볼록':2,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-1015', date:'2026-09-06', time:'19:35', line:'A라인', proc:'3', st:'ok',     conf:94, score:0.13, bead:3.5, convex:0.9,
   p:{'스패터':24,'과용입':16,'언더컷':10,'크레이터 균열':8,'과볼록':5,'기공':4,'융합 불량':2,'오버랩':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-1014', date:'2026-09-06', time:'16:39', line:'A라인', proc:'1', st:'ok',     conf:96, score:0.18, bead:3.9, convex:1.8,
   p:{'크레이터 균열':28,'과볼록':24,'언더컷':15,'융합 불량':11,'스패터':5,'용락':3,'기공':2,'과용입':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-1043', date:'2026-09-06', time:'16:31', line:'A라인', proc:'1', st:'ok',     conf:96, score:0.22, bead:3.0, convex:0.9,
   p:{'기공':23,'스패터':18,'언더컷':9,'과볼록':7,'과용입':6,'오버랩':5,'융합 불량':4,'용락':2,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1042', date:'2026-09-06', time:'16:26', line:'B라인', proc:'1', st:'ng',     conf:84, score:0.84, bead:3.2, convex:1.1,
   p:{'기공':84,'스패터':31,'언더컷':14,'과볼록':11,'과용입':9,'오버랩':7,'융합 불량':5,'용락':3,'크레이터 균열':2}, notify:true, read:true,
   memo:{judge:'결함', at:'2026-09-06 16:33', text:'가스 유량 18 → 20L/min 올리고 재용접. 기공 잡힘.'}},
  {id:'W-1041', date:'2026-09-06', time:'16:21', line:'A라인', proc:'3', st:'hold',   conf:87, score:0.76, bead:4.0, convex:1.8,
   p:{'스패터':87,'기공':85,'언더컷':81,'과용입':44,'과볼록':33,'오버랩':24,'융합 불량':18,'용락':7,'크레이터 균열':4}, notify:true, read:true,
   memo:{judge:'정상', at:'2026-09-06 16:29', text:'확대해서 보니 표면 이물질이 스패터로 잡힌 것. 실제 비드는 이상 없어 정상 처리.'}},
  {id:'W-1040', date:'2026-09-06', time:'16:18', line:'B라인', proc:'2', st:'ok',     conf:97, score:0.17, bead:3.1, convex:0.8,
   p:{'기공':19,'스패터':14,'언더컷':8,'과볼록':6,'과용입':5,'오버랩':4,'융합 불량':3,'용락':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1013', date:'2026-09-06', time:'15:58', line:'A라인', proc:'3', st:'ok',     conf:86, score:0.11, bead:3.0, convex:1.1,
   p:{'크레이터 균열':26,'용락':9,'스패터':5,'과볼록':4,'융합 불량':3,'과용입':2,'언더컷':1,'기공':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-1012', date:'2026-09-06', time:'14:50', line:'A라인', proc:'1', st:'ok',     conf:91, score:0.25, bead:4.0, convex:1.2,
   p:{'기공':42,'과볼록':30,'언더컷':24,'스패터':16,'융합 불량':10,'오버랩':6,'크레이터 균열':3,'과용입':2,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-1011', date:'2026-09-06', time:'12:54', line:'B라인', proc:'2', st:'ok',     conf:96, score:0.08, bead:3.8, convex:1.7,
   p:{'용락':36,'크레이터 균열':31,'기공':24,'스패터':21,'오버랩':14,'언더컷':10,'융합 불량':8,'과볼록':3,'과용입':2}, notify:false, read:true, memo:null},
  {id:'W-1010', date:'2026-09-06', time:'12:11', line:'B라인', proc:'1', st:'ok',     conf:88, score:0.09, bead:3.5, convex:1.8,
   p:{'크레이터 균열':41,'스패터':34,'과볼록':14,'기공':8,'언더컷':5,'용락':3,'과용입':2,'오버랩':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-1009', date:'2026-09-06', time:'06:24', line:'B라인', proc:'3', st:'ok',     conf:92, score:0.29, bead:3.2, convex:1.8,
   p:{'융합 불량':24,'과볼록':20,'용락':12,'오버랩':7,'스패터':4,'기공':2,'언더컷':1,'과용입':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1008', date:'2026-09-05', time:'23:09', line:'A라인', proc:'3', st:'ok',     conf:86, score:0.17, bead:4.2, convex:1.7,
   p:{'언더컷':35,'과용입':23,'크레이터 균열':17,'오버랩':13,'용락':10,'융합 불량':8,'과볼록':6,'스패터':2,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-1007', date:'2026-09-05', time:'22:29', line:'B라인', proc:'3', st:'ok',     conf:97, score:0.31, bead:3.2, convex:1.7,
   p:{'오버랩':18,'과용입':12,'기공':6,'과볼록':5,'스패터':3,'융합 불량':2,'용락':1,'크레이터 균열':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-1006', date:'2026-09-05', time:'20:09', line:'A라인', proc:'2', st:'ok',     conf:92, score:0.22, bead:3.9, convex:1.0,
   p:{'언더컷':16,'과볼록':9,'오버랩':7,'스패터':5,'융합 불량':3,'기공':2,'크레이터 균열':1,'용락':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-1005', date:'2026-09-05', time:'14:56', line:'A라인', proc:'2', st:'ok',     conf:95, score:0.23, bead:3.0, convex:1.0,
   p:{'언더컷':42,'과볼록':30,'스패터':16,'과용입':12,'오버랩':9,'기공':7,'크레이터 균열':3,'용락':2,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-1004', date:'2026-09-05', time:'13:46', line:'A라인', proc:'1', st:'ok',     conf:87, score:0.26, bead:3.5, convex:1.0,
   p:{'오버랩':35,'스패터':21,'과용입':16,'융합 불량':11,'과볼록':7,'기공':3,'크레이터 균열':1,'언더컷':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-1003', date:'2026-09-05', time:'12:52', line:'B라인', proc:'3', st:'ok',     conf:87, score:0.3, bead:3.4, convex:1.8,
   p:{'언더컷':21,'크레이터 균열':16,'과용입':11,'과볼록':7,'융합 불량':4,'스패터':2,'오버랩':1,'용락':1,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-1039', date:'2026-09-05', time:'11:12', line:'A라인', proc:'2', st:'ok',     conf:95, score:0.25, bead:3.0, convex:1.0,
   p:{'기공':26,'스패터':20,'언더컷':11,'과볼록':8,'과용입':6,'오버랩':5,'융합 불량':4,'용락':2,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1038', date:'2026-09-05', time:'11:07', line:'B라인', proc:'1', st:'ng',     conf:86, score:0.86, bead:3.4, convex:1.3,
   p:{'과용입':86,'기공':38,'스패터':29,'언더컷':15,'과볼록':11,'오버랩':8,'융합 불량':6,'용락':3,'크레이터 균열':2}, notify:true, read:true,
   memo:{judge:'결함', at:'2026-09-05 11:11', text:'전류 살짝 낮추고 속도 조정. 다음 건부터 정상.'}},
  {id:'W-1037', date:'2026-09-05', time:'11:02', line:'A라인', proc:'1', st:'ok',     conf:96, score:0.20, bead:3.1, convex:0.9,
   p:{'기공':22,'스패터':17,'언더컷':9,'과볼록':7,'과용입':5,'오버랩':4,'융합 불량':3,'용락':2,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-1036', date:'2026-09-05', time:'10:58', line:'B라인', proc:'3', st:'hold',   conf:85, score:0.75, bead:4.0, convex:1.8,
   p:{'스패터':85,'기공':83,'언더컷':80,'과용입':43,'과볼록':32,'오버랩':23,'융합 불량':17,'용락':6,'크레이터 균열':4}, notify:true, read:true, memo:{judge:'판단 보류', at:'2026-09-05 11:20', by:'20240004 독고수진', text:'스패터 다수지만 비드 형상은 양호. 표면 스패터 제거 후 재검사 대기.'}},
  {id:'W-1035', date:'2026-09-05', time:'10:53', line:'B라인', proc:'2', st:'ng',     conf:86, score:0.85, bead:3.4, convex:1.3,
   p:{'용락':86,'기공':32,'스패터':21,'언더컷':13,'과볼록':10,'과용입':8,'오버랩':6,'융합 불량':5,'크레이터 균열':2}, notify:true, read:true, memo:null,
   confirmed:{by:'20240004 독고수진', at:'2026-09-05 10:56'}},
  {id:'W-1002', date:'2026-09-05', time:'10:48', line:'B라인', proc:'2', st:'ok',     conf:90, score:0.24, bead:3.5, convex:1.0,
   p:{'용락':38,'융합 불량':31,'크레이터 균열':19,'과볼록':12,'기공':7,'오버랩':4,'과용입':3,'스패터':2,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-1034', date:'2026-09-05', time:'10:47', line:'A라인', proc:'3', st:'ng',     conf:85, score:0.84, bead:3.3, convex:1.2,
   p:{'크레이터 균열':85,'기공':35,'스패터':23,'언더컷':14,'과볼록':11,'과용입':8,'오버랩':6,'융합 불량':5,'용락':3}, notify:true, read:true,
   memo:{judge:'결함', at:'2026-09-05 10:50', text:'끝단 크레이터 처리 없이 종료됨. 크레이터 필러 시간 0.5초 추가하고 재용접.'}},
  {id:'W-1033', date:'2026-09-05', time:'10:41', line:'A라인', proc:'2', st:'hold',   conf:84, score:0.73, bead:4.1, convex:1.9,
   p:{'과용입':84,'기공':82,'언더컷':81,'스패터':39,'과볼록':30,'오버랩':21,'융합 불량':16,'용락':6,'크레이터 균열':4}, notify:true, read:true, memo:{judge:'결함', at:'2026-09-05 10:58', by:'20240001 김길동', text:'과용입 확인. 전류 200 → 185A로 낮추고 재용접함.'}},
  {id:'W-1032', date:'2026-09-05', time:'10:35', line:'A라인', proc:'3', st:'ng',     conf:87, score:0.86, bead:3.5, convex:1.3,
   p:{'기공':30,'스패터':22,'언더컷':13,'과볼록':10,'과용입':8,'오버랩':6,'융합 불량':5,'용락':3,'크레이터 균열':87}, notify:true, read:true, memo:{judge:'결함', at:'2026-09-05 10:40', by:'20240002 크리스티나', text:'크레이터 균열 87%. 크레이터 채움 후 재용접, 정상 확인.'}},
  {id:'W-1031', date:'2026-09-05', time:'10:29', line:'A라인', proc:'1', st:'hold',   conf:83, score:0.74, bead:4.0, convex:1.8,
   p:{'기공':83,'스패터':82,'과볼록':80,'언더컷':41,'과용입':30,'오버랩':22,'융합 불량':16,'용락':6,'크레이터 균열':4}, notify:true, read:true, memo:{judge:'결함', at:'2026-09-05 10:36', by:'20240001 김길동', text:'기공·스패터 동시 초과. 가스 유량 18 → 20L/min, 속도 소폭 낮춤. 재검사 통과.'}},
  {id:'W-1030', date:'2026-09-05', time:'10:23', line:'A라인', proc:'3', st:'ng',     conf:86, score:0.85, bead:3.4, convex:1.3,
   p:{'언더컷':86,'기공':31,'스패터':22,'과볼록':12,'과용입':9,'오버랩':7,'융합 불량':5,'용락':3,'크레이터 균열':2}, notify:true, read:true, memo:{judge:'결함', at:'2026-09-05 10:30', by:'20240002 크리스티나', text:'언더컷 86%. 전류 190 → 175A로 낮추고 토치 각도 재조정.'}},
  {id:'W-1029', date:'2026-09-05', time:'10:17', line:'B라인', proc:'1', st:'hold',   conf:85, score:0.73, bead:3.9, convex:1.7,
   p:{'과용입':85,'언더컷':82,'기공':80,'스패터':38,'과볼록':29,'오버랩':21,'융합 불량':15,'용락':6,'크레이터 균열':4}, notify:true, read:true, memo:{judge:'결함', at:'2026-09-05 10:24', by:'20240003 박수진', text:'과용입·언더컷 초과. 전류 185 → 170A, 재검사 통과.'}},
  {id:'W-1028', date:'2026-09-05', time:'10:11', line:'B라인', proc:'3', st:'ng',     conf:87, score:0.86, bead:3.5, convex:1.4,
   p:{'기공':87,'스패터':33,'언더컷':14,'과볼록':11,'과용입':8,'오버랩':6,'융합 불량':5,'용락':3,'크레이터 균열':2}, notify:true, read:true, memo:{judge:'결함', at:'2026-09-05 10:18', by:'20240004 독고수진', text:'기공 87%. 모재 표면 유분 제거 후 재용접, 정상 확인.'}},
  {id:'W-1001', date:'2026-09-05', time:'07:21', line:'B라인', proc:'1', st:'ok',     conf:96, score:0.09, bead:4.1, convex:1.5,
   p:{'과용입':31,'기공':26,'용락':23,'융합 불량':19,'언더컷':14,'스패터':9,'오버랩':6,'크레이터 균열':5,'과볼록':3}, notify:false, read:true, memo:null},
  {id:'W-1000', date:'2026-09-05', time:'06:20', line:'B라인', proc:'2', st:'ok',     conf:95, score:0.1, bead:3.6, convex:1.0,
   p:{'기공':38,'크레이터 균열':24,'오버랩':17,'스패터':10,'과볼록':6,'용락':5,'언더컷':2,'융합 불량':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0999', date:'2026-09-04', time:'23:38', line:'B라인', proc:'3', st:'ok',     conf:97, score:0.18, bead:4.0, convex:1.2,
   p:{'과볼록':34,'용락':22,'융합 불량':12,'언더컷':8,'오버랩':4,'스패터':2,'기공':1,'과용입':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-0998', date:'2026-09-04', time:'20:26', line:'A라인', proc:'1', st:'ok',     conf:94, score:0.29, bead:3.6, convex:0.9,
   p:{'용락':20,'과용입':16,'기공':13,'크레이터 균열':11,'과볼록':9,'오버랩':6,'스패터':4,'언더컷':3,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0997', date:'2026-09-04', time:'17:28', line:'B라인', proc:'2', st:'ok',     conf:86, score:0.28, bead:3.3, convex:1.7,
   p:{'크레이터 균열':31,'용락':21,'오버랩':12,'과용입':9,'융합 불량':5,'과볼록':4,'기공':2,'스패터':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0996', date:'2026-09-04', time:'13:28', line:'A라인', proc:'3', st:'ok',     conf:93, score:0.12, bead:4.1, convex:1.9,
   p:{'크레이터 균열':23,'언더컷':18,'과용입':12,'오버랩':10,'스패터':8,'과볼록':3,'기공':1,'용락':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0995', date:'2026-09-04', time:'13:15', line:'A라인', proc:'3', st:'ok',     conf:89, score:0.18, bead:3.3, convex:1.1,
   p:{'크레이터 균열':39,'기공':21,'스패터':18,'언더컷':14,'오버랩':9,'융합 불량':7,'과용입':5,'용락':4,'과볼록':3}, notify:false, read:true, memo:null},
  {id:'W-0994', date:'2026-09-04', time:'12:12', line:'A라인', proc:'3', st:'ok',     conf:96, score:0.26, bead:3.1, convex:1.0,
   p:{'스패터':30,'융합 불량':15,'과볼록':10,'용락':7,'과용입':5,'크레이터 균열':3,'오버랩':1,'기공':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0993', date:'2026-09-04', time:'07:32', line:'A라인', proc:'1', st:'ok',     conf:95, score:0.21, bead:3.5, convex:1.8,
   p:{'과용입':20,'용락':16,'오버랩':9,'크레이터 균열':7,'과볼록':3,'스패터':2,'융합 불량':1,'기공':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0992', date:'2026-09-04', time:'06:44', line:'B라인', proc:'3', st:'ok',     conf:96, score:0.3, bead:3.5, convex:1.7,
   p:{'용락':22,'오버랩':14,'과볼록':9,'융합 불량':4,'스패터':3,'기공':1,'언더컷':1,'과용입':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-0991', date:'2026-09-04', time:'06:16', line:'B라인', proc:'2', st:'ok',     conf:97, score:0.23, bead:3.7, convex:1.9,
   p:{'융합 불량':27,'과볼록':20,'오버랩':11,'기공':8,'스패터':6,'용락':5,'크레이터 균열':3,'언더컷':2,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0990', date:'2026-09-04', time:'03:38', line:'A라인', proc:'2', st:'ok',     conf:90, score:0.27, bead:4.2, convex:1.2,
   p:{'언더컷':33,'용락':29,'크레이터 균열':26,'기공':18,'과용입':12,'융합 불량':8,'과볼록':6,'오버랩':2,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0989', date:'2026-09-03', time:'16:27', line:'B라인', proc:'2', st:'ok',     conf:94, score:0.22, bead:4.0, convex:1.1,
   p:{'크레이터 균열':37,'오버랩':22,'기공':14,'용락':8,'융합 불량':4,'언더컷':1,'스패터':1,'과볼록':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0988', date:'2026-09-03', time:'16:15', line:'A라인', proc:'3', st:'ok',     conf:89, score:0.24, bead:3.5, convex:1.7,
   p:{'융합 불량':17,'크레이터 균열':14,'스패터':9,'과용입':6,'오버랩':3,'용락':2,'기공':1,'언더컷':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0987', date:'2026-09-03', time:'16:11', line:'A라인', proc:'3', st:'ok',     conf:88, score:0.27, bead:3.5, convex:1.3,
   p:{'기공':17,'용락':8,'오버랩':5,'스패터':3,'과용입':2,'과볼록':1,'융합 불량':1,'크레이터 균열':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0986', date:'2026-09-03', time:'10:53', line:'B라인', proc:'1', st:'ok',     conf:91, score:0.13, bead:3.1, convex:1.3,
   p:{'기공':29,'융합 불량':24,'크레이터 균열':21,'과볼록':15,'스패터':13,'언더컷':11,'오버랩':8,'용락':3,'과용입':2}, notify:false, read:true, memo:null},
  {id:'W-0985', date:'2026-09-03', time:'10:18', line:'B라인', proc:'1', st:'ok',     conf:90, score:0.1, bead:3.3, convex:1.5,
   p:{'용락':22,'기공':12,'과용입':7,'오버랩':3,'크레이터 균열':2,'스패터':1,'과볼록':1,'융합 불량':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0984', date:'2026-09-03', time:'06:50', line:'A라인', proc:'3', st:'ok',     conf:92, score:0.22, bead:3.9, convex:1.1,
   p:{'크레이터 균열':42,'기공':33,'오버랩':15,'과용입':11,'과볼록':7,'스패터':4,'용락':2,'융합 불량':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0983', date:'2026-09-03', time:'06:11', line:'B라인', proc:'3', st:'ok',     conf:91, score:0.14, bead:4.2, convex:1.0,
   p:{'기공':37,'용락':25,'언더컷':20,'과볼록':12,'크레이터 균열':6,'융합 불량':2,'스패터':1,'과용입':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0982', date:'2026-09-03', time:'04:24', line:'A라인', proc:'2', st:'ok',     conf:87, score:0.16, bead:3.3, convex:1.6,
   p:{'스패터':16,'과볼록':11,'용락':7,'크레이터 균열':4,'과용입':2,'오버랩':1,'융합 불량':1,'언더컷':1,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-0981', date:'2026-09-03', time:'04:21', line:'A라인', proc:'1', st:'ok',     conf:97, score:0.09, bead:4.0, convex:1.6,
   p:{'스패터':41,'융합 불량':26,'언더컷':18,'과볼록':10,'과용입':5,'오버랩':3,'기공':2,'용락':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-0980', date:'2026-09-03', time:'02:02', line:'B라인', proc:'1', st:'ok',     conf:87, score:0.21, bead:4.1, convex:1.2,
   p:{'용락':18,'스패터':12,'크레이터 균열':6,'융합 불량':3,'기공':2,'과용입':1,'언더컷':1,'오버랩':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0979', date:'2026-09-02', time:'20:26', line:'B라인', proc:'3', st:'ok',     conf:86, score:0.18, bead:4.0, convex:1.2,
   p:{'오버랩':33,'융합 불량':29,'기공':24,'크레이터 균열':14,'과볼록':9,'스패터':7,'언더컷':5,'용락':3,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0978', date:'2026-09-02', time:'19:04', line:'B라인', proc:'3', st:'ok',     conf:89, score:0.24, bead:3.6, convex:1.3,
   p:{'오버랩':42,'크레이터 균열':25,'기공':22,'융합 불량':18,'언더컷':13,'과볼록':11,'용락':8,'스패터':2,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0977', date:'2026-09-02', time:'15:56', line:'A라인', proc:'1', st:'ok',     conf:95, score:0.16, bead:4.1, convex:1.3,
   p:{'기공':33,'크레이터 균열':19,'용락':10,'융합 불량':7,'오버랩':5,'언더컷':3,'스패터':2,'과용입':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0976', date:'2026-09-02', time:'15:11', line:'A라인', proc:'2', st:'ok',     conf:95, score:0.29, bead:3.1, convex:1.5,
   p:{'과용입':16,'언더컷':10,'융합 불량':5,'용락':4,'크레이터 균열':3,'오버랩':1,'기공':1,'과볼록':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0975', date:'2026-09-02', time:'14:37', line:'A라인', proc:'2', st:'ok',     conf:91, score:0.13, bead:3.2, convex:1.5,
   p:{'크레이터 균열':42,'과볼록':37,'기공':20,'언더컷':16,'용락':9,'과용입':5,'융합 불량':3,'오버랩':2,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0974', date:'2026-09-02', time:'09:37', line:'B라인', proc:'1', st:'ok',     conf:94, score:0.2, bead:4.0, convex:1.2,
   p:{'크레이터 균열':23,'오버랩':19,'과볼록':14,'언더컷':9,'스패터':5,'용락':4,'과용입':2,'융합 불량':1,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-0973', date:'2026-09-02', time:'09:35', line:'B라인', proc:'1', st:'ok',     conf:97, score:0.3, bead:3.9, convex:1.3,
   p:{'기공':18,'용락':6,'과용입':3,'과볼록':2,'스패터':1,'언더컷':1,'크레이터 균열':1,'융합 불량':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0972', date:'2026-09-02', time:'08:55', line:'A라인', proc:'3', st:'ok',     conf:87, score:0.07, bead:3.2, convex:1.1,
   p:{'기공':22,'융합 불량':17,'과용입':11,'크레이터 균열':8,'스패터':5,'오버랩':3,'언더컷':2,'과볼록':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0971', date:'2026-09-02', time:'07:43', line:'B라인', proc:'3', st:'ok',     conf:90, score:0.28, bead:3.1, convex:1.7,
   p:{'언더컷':35,'융합 불량':22,'기공':13,'용락':7,'크레이터 균열':3,'오버랩':2,'과용입':1,'스패터':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0970', date:'2026-09-02', time:'07:35', line:'A라인', proc:'3', st:'ok',     conf:87, score:0.29, bead:3.2, convex:1.8,
   p:{'크레이터 균열':25,'언더컷':14,'과용입':8,'용락':5,'기공':2,'과볼록':1,'융합 불량':1,'스패터':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0969', date:'2026-09-02', time:'03:23', line:'B라인', proc:'2', st:'ok',     conf:86, score:0.12, bead:3.3, convex:1.4,
   p:{'언더컷':42,'과용입':27,'크레이터 균열':17,'용락':14,'융합 불량':9,'스패터':5,'과볼록':3,'기공':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0968', date:'2026-09-02', time:'01:02', line:'A라인', proc:'2', st:'ok',     conf:87, score:0.27, bead:3.5, convex:1.1,
   p:{'기공':24,'융합 불량':20,'오버랩':12,'언더컷':9,'크레이터 균열':7,'과용입':2,'과볼록':1,'스패터':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0967', date:'2026-09-01', time:'22:58', line:'A라인', proc:'1', st:'ok',     conf:90, score:0.3, bead:3.2, convex:1.4,
   p:{'오버랩':40,'기공':33,'크레이터 균열':21,'과용입':11,'융합 불량':5,'언더컷':4,'과볼록':3,'용락':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0966', date:'2026-09-01', time:'19:11', line:'B라인', proc:'3', st:'ok',     conf:86, score:0.3, bead:3.7, convex:1.3,
   p:{'기공':16,'과볼록':11,'오버랩':7,'언더컷':5,'과용입':2,'스패터':1,'크레이터 균열':1,'용락':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0965', date:'2026-09-01', time:'18:11', line:'A라인', proc:'2', st:'ok',     conf:94, score:0.09, bead:3.5, convex:1.9,
   p:{'크레이터 균열':23,'스패터':15,'언더컷':7,'기공':3,'오버랩':1,'과볼록':1,'융합 불량':1,'용락':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0964', date:'2026-09-01', time:'15:55', line:'B라인', proc:'2', st:'ok',     conf:94, score:0.15, bead:4.1, convex:1.7,
   p:{'스패터':35,'융합 불량':21,'과볼록':17,'언더컷':12,'과용입':7,'크레이터 균열':5,'기공':4,'오버랩':3,'용락':2}, notify:false, read:true, memo:null},
  {id:'W-0963', date:'2026-09-01', time:'14:49', line:'B라인', proc:'1', st:'ok',     conf:92, score:0.25, bead:3.1, convex:1.8,
   p:{'기공':41,'과볼록':26,'크레이터 균열':19,'스패터':10,'과용입':5,'오버랩':2,'언더컷':1,'용락':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0962', date:'2026-09-01', time:'14:19', line:'B라인', proc:'1', st:'ok',     conf:86, score:0.2, bead:3.9, convex:1.7,
   p:{'기공':20,'오버랩':15,'크레이터 균열':8,'융합 불량':6,'용락':3,'스패터':2,'과용입':1,'언더컷':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0961', date:'2026-09-01', time:'10:01', line:'A라인', proc:'3', st:'ok',     conf:92, score:0.31, bead:4.2, convex:1.7,
   p:{'스패터':41,'언더컷':36,'융합 불량':25,'크레이터 균열':13,'과볼록':8,'오버랩':5,'기공':3,'용락':2,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0960', date:'2026-09-01', time:'02:42', line:'B라인', proc:'3', st:'ok',     conf:92, score:0.12, bead:3.3, convex:1.6,
   p:{'언더컷':37,'융합 불량':29,'과용입':25,'오버랩':17,'기공':10,'용락':8,'과볼록':4,'크레이터 균열':2,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0959', date:'2026-09-01', time:'02:14', line:'A라인', proc:'1', st:'ok',     conf:95, score:0.26, bead:3.5, convex:1.0,
   p:{'스패터':38,'오버랩':21,'융합 불량':14,'크레이터 균열':11,'용락':6,'언더컷':3,'과볼록':2,'기공':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0958', date:'2026-09-01', time:'01:53', line:'A라인', proc:'3', st:'ok',     conf:91, score:0.12, bead:3.3, convex:1.2,
   p:{'스패터':20,'기공':13,'융합 불량':11,'과용입':6,'오버랩':5,'언더컷':3,'용락':1,'크레이터 균열':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0957', date:'2026-09-01', time:'00:17', line:'A라인', proc:'2', st:'ok',     conf:88, score:0.15, bead:3.5, convex:1.5,
   p:{'크레이터 균열':26,'기공':19,'융합 불량':15,'과용입':12,'언더컷':9,'스패터':7,'과볼록':5,'용락':3,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0956', date:'2026-08-31', time:'14:19', line:'A라인', proc:'3', st:'ok',     conf:95, score:0.29, bead:4.1, convex:1.1,
   p:{'융합 불량':36,'과용입':26,'용락':21,'오버랩':8,'기공':6,'언더컷':5,'과볼록':3,'크레이터 균열':2,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0955', date:'2026-08-31', time:'10:42', line:'B라인', proc:'2', st:'ok',     conf:92, score:0.23, bead:4.0, convex:1.8,
   p:{'오버랩':20,'융합 불량':11,'용락':7,'스패터':5,'기공':4,'과볼록':3,'언더컷':2,'과용입':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-0954', date:'2026-08-31', time:'10:42', line:'A라인', proc:'1', st:'ok',     conf:90, score:0.25, bead:3.0, convex:1.2,
   p:{'스패터':20,'과용입':15,'용락':10,'언더컷':5,'융합 불량':4,'크레이터 균열':2,'기공':1,'과볼록':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0953', date:'2026-08-31', time:'07:35', line:'A라인', proc:'3', st:'ok',     conf:87, score:0.1, bead:3.9, convex:0.9,
   p:{'기공':27,'스패터':20,'용락':11,'융합 불량':6,'과용입':4,'과볼록':3,'오버랩':2,'크레이터 균열':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0952', date:'2026-08-31', time:'07:15', line:'A라인', proc:'2', st:'ok',     conf:95, score:0.07, bead:3.5, convex:0.9,
   p:{'스패터':26,'과볼록':16,'언더컷':12,'용락':6,'융합 불량':4,'과용입':3,'기공':2,'크레이터 균열':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0951', date:'2026-08-31', time:'05:47', line:'B라인', proc:'1', st:'ok',     conf:94, score:0.21, bead:4.1, convex:1.3,
   p:{'융합 불량':34,'언더컷':23,'크레이터 균열':12,'용락':9,'스패터':5,'오버랩':4,'과볼록':2,'과용입':1,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-0950', date:'2026-08-31', time:'05:16', line:'A라인', proc:'3', st:'ok',     conf:94, score:0.29, bead:3.1, convex:1.8,
   p:{'스패터':41,'기공':31,'과용입':21,'크레이터 균열':16,'오버랩':10,'용락':7,'과볼록':5,'융합 불량':3,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0949', date:'2026-08-31', time:'04:43', line:'A라인', proc:'2', st:'ok',     conf:95, score:0.19, bead:3.7, convex:1.3,
   p:{'과용입':38,'크레이터 균열':22,'용락':14,'과볼록':10,'기공':4,'언더컷':2,'융합 불량':1,'오버랩':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0948', date:'2026-08-31', time:'02:01', line:'B라인', proc:'2', st:'ok',     conf:87, score:0.1, bead:4.0, convex:1.7,
   p:{'용락':21,'기공':18,'스패터':12,'오버랩':9,'언더컷':8,'과용입':5,'융합 불량':3,'과볼록':2,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-0947', date:'2026-08-31', time:'01:32', line:'B라인', proc:'3', st:'ok',     conf:89, score:0.31, bead:3.1, convex:1.6,
   p:{'융합 불량':36,'스패터':29,'크레이터 균열':25,'오버랩':15,'용락':9,'언더컷':7,'기공':4,'과볼록':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0946', date:'2026-08-30', time:'23:14', line:'A라인', proc:'2', st:'ok',     conf:97, score:0.09, bead:3.6, convex:1.9,
   p:{'과용입':32,'융합 불량':19,'오버랩':11,'크레이터 균열':8,'언더컷':6,'과볼록':5,'기공':4,'스패터':3,'용락':2}, notify:false, read:true, memo:null},
  {id:'W-0945', date:'2026-08-30', time:'19:33', line:'A라인', proc:'2', st:'ok',     conf:92, score:0.15, bead:3.2, convex:1.5,
   p:{'과용입':34,'스패터':23,'언더컷':19,'기공':16,'오버랩':6,'크레이터 균열':4,'융합 불량':2,'용락':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0944', date:'2026-08-30', time:'17:58', line:'A라인', proc:'2', st:'ok',     conf:90, score:0.3, bead:3.7, convex:1.8,
   p:{'크레이터 균열':40,'용락':28,'스패터':20,'과볼록':11,'언더컷':7,'기공':4,'융합 불량':2,'과용입':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0943', date:'2026-08-30', time:'16:33', line:'A라인', proc:'3', st:'ok',     conf:87, score:0.24, bead:3.3, convex:1.8,
   p:{'과볼록':26,'용락':15,'크레이터 균열':8,'오버랩':5,'기공':3,'융합 불량':1,'언더컷':1,'과용입':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0942', date:'2026-08-30', time:'15:55', line:'A라인', proc:'3', st:'ok',     conf:93, score:0.16, bead:3.7, convex:1.3,
   p:{'과볼록':35,'오버랩':22,'과용입':16,'기공':8,'크레이터 균열':6,'언더컷':5,'용락':4,'스패터':2,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0941', date:'2026-08-30', time:'15:42', line:'B라인', proc:'1', st:'ok',     conf:88, score:0.09, bead:3.4, convex:1.7,
   p:{'과볼록':29,'과용입':24,'융합 불량':15,'기공':13,'스패터':10,'오버랩':8,'크레이터 균열':4,'언더컷':2,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0940', date:'2026-08-30', time:'14:18', line:'B라인', proc:'3', st:'ok',     conf:86, score:0.26, bead:3.8, convex:1.7,
   p:{'용락':24,'언더컷':14,'융합 불량':10,'크레이터 균열':6,'기공':2,'오버랩':1,'과용입':1,'스패터':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0939', date:'2026-08-30', time:'14:07', line:'B라인', proc:'1', st:'ok',     conf:88, score:0.22, bead:3.0, convex:1.0,
   p:{'과볼록':33,'언더컷':29,'융합 불량':23,'스패터':12,'기공':9,'오버랩':5,'크레이터 균열':4,'용락':2,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0938', date:'2026-08-30', time:'12:59', line:'B라인', proc:'1', st:'ok',     conf:88, score:0.15, bead:3.3, convex:1.8,
   p:{'기공':27,'융합 불량':24,'오버랩':11,'과볼록':6,'스패터':5,'과용입':3,'용락':1,'언더컷':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-0937', date:'2026-08-30', time:'07:03', line:'A라인', proc:'1', st:'ok',     conf:93, score:0.24, bead:3.3, convex:0.9,
   p:{'용락':23,'과볼록':15,'융합 불량':6,'스패터':4,'크레이터 균열':2,'오버랩':1,'과용입':1,'기공':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0936', date:'2026-08-29', time:'21:46', line:'B라인', proc:'1', st:'ok',     conf:87, score:0.23, bead:4.0, convex:1.7,
   p:{'기공':38,'오버랩':29,'스패터':21,'과용입':12,'과볼록':9,'융합 불량':3,'용락':1,'크레이터 균열':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0935', date:'2026-08-29', time:'19:49', line:'A라인', proc:'2', st:'ok',     conf:92, score:0.15, bead:4.1, convex:1.0,
   p:{'스패터':29,'언더컷':16,'크레이터 균열':10,'과용입':8,'기공':5,'과볼록':4,'융합 불량':2,'용락':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0934', date:'2026-08-29', time:'18:05', line:'B라인', proc:'3', st:'ok',     conf:94, score:0.11, bead:3.2, convex:1.0,
   p:{'크레이터 균열':37,'오버랩':21,'과용입':17,'언더컷':14,'기공':10,'스패터':8,'융합 불량':6,'과볼록':5,'용락':3}, notify:false, read:true, memo:null},
  {id:'W-0933', date:'2026-08-29', time:'17:51', line:'A라인', proc:'3', st:'ok',     conf:90, score:0.3, bead:4.1, convex:1.3,
   p:{'용락':40,'크레이터 균열':22,'과용입':14,'기공':9,'언더컷':5,'융합 불량':4,'과볼록':3,'스패터':2,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0932', date:'2026-08-29', time:'17:47', line:'B라인', proc:'3', st:'ok',     conf:97, score:0.3, bead:3.3, convex:1.5,
   p:{'기공':41,'언더컷':25,'스패터':18,'용락':7,'오버랩':5,'크레이터 균열':3,'융합 불량':2,'과볼록':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0931', date:'2026-08-29', time:'16:59', line:'A라인', proc:'2', st:'ok',     conf:90, score:0.23, bead:3.4, convex:1.1,
   p:{'오버랩':22,'융합 불량':12,'언더컷':7,'기공':5,'용락':2,'과볼록':1,'스패터':1,'크레이터 균열':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0930', date:'2026-08-29', time:'16:11', line:'B라인', proc:'1', st:'ok',     conf:86, score:0.08, bead:3.3, convex:1.5,
   p:{'과용입':29,'기공':21,'과볼록':14,'오버랩':12,'언더컷':7,'크레이터 균열':5,'융합 불량':1,'용락':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0929', date:'2026-08-29', time:'07:32', line:'B라인', proc:'2', st:'ok',     conf:96, score:0.08, bead:3.7, convex:1.2,
   p:{'언더컷':25,'오버랩':21,'과볼록':18,'크레이터 균열':12,'기공':5,'융합 불량':4,'과용입':2,'스패터':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0928', date:'2026-08-29', time:'04:08', line:'A라인', proc:'3', st:'ok',     conf:95, score:0.08, bead:3.9, convex:1.7,
   p:{'언더컷':33,'스패터':29,'크레이터 균열':16,'과용입':12,'오버랩':7,'기공':4,'용락':3,'과볼록':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0927', date:'2026-08-29', time:'03:36', line:'A라인', proc:'3', st:'ok',     conf:91, score:0.08, bead:3.6, convex:1.3,
   p:{'과용입':41,'기공':22,'과볼록':13,'스패터':7,'크레이터 균열':6,'융합 불량':4,'오버랩':2,'언더컷':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0926', date:'2026-08-29', time:'00:42', line:'A라인', proc:'2', st:'ok',     conf:90, score:0.2, bead:3.7, convex:1.6,
   p:{'과용입':20,'오버랩':13,'스패터':11,'용락':8,'크레이터 균열':5,'융합 불량':3,'언더컷':1,'과볼록':1,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-0925', date:'2026-08-28', time:'19:28', line:'B라인', proc:'2', st:'ok',     conf:95, score:0.16, bead:4.0, convex:1.5,
   p:{'오버랩':30,'과용입':26,'언더컷':18,'용락':13,'기공':7,'융합 불량':5,'크레이터 균열':4,'과볼록':3,'스패터':2}, notify:false, read:true, memo:null},
  {id:'W-0924', date:'2026-08-28', time:'17:14', line:'B라인', proc:'1', st:'ok',     conf:91, score:0.17, bead:3.3, convex:1.8,
   p:{'과용입':34,'스패터':28,'기공':20,'언더컷':14,'융합 불량':8,'과볼록':4,'크레이터 균열':2,'오버랩':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0923', date:'2026-08-28', time:'16:44', line:'A라인', proc:'2', st:'ok',     conf:93, score:0.19, bead:4.1, convex:1.0,
   p:{'과용입':35,'오버랩':30,'스패터':23,'용락':14,'과볼록':7,'기공':5,'언더컷':2,'크레이터 균열':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0922', date:'2026-08-28', time:'14:55', line:'A라인', proc:'3', st:'ok',     conf:96, score:0.13, bead:3.9, convex:1.7,
   p:{'기공':11,'융합 불량':8,'과볼록':6,'언더컷':4,'크레이터 균열':3,'과용입':2,'용락':1,'스패터':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0921', date:'2026-08-28', time:'14:52', line:'B라인', proc:'2', st:'ok',     conf:94, score:0.08, bead:3.3, convex:0.9,
   p:{'과용입':37,'스패터':26,'과볼록':18,'언더컷':12,'융합 불량':9,'크레이터 균열':4,'기공':2,'오버랩':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0920', date:'2026-08-28', time:'10:59', line:'A라인', proc:'2', st:'ok',     conf:93, score:0.3, bead:3.8, convex:1.2,
   p:{'언더컷':37,'오버랩':29,'과용입':24,'스패터':18,'크레이터 균열':15,'융합 불량':7,'용락':3,'기공':1,'과볼록':1}, notify:false, read:true, memo:null},
  {id:'W-0919', date:'2026-08-28', time:'07:30', line:'B라인', proc:'3', st:'ok',     conf:95, score:0.16, bead:3.0, convex:1.5,
   p:{'과볼록':22,'융합 불량':14,'과용입':9,'크레이터 균열':5,'기공':3,'용락':1,'스패터':1,'오버랩':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0918', date:'2026-08-28', time:'05:56', line:'A라인', proc:'3', st:'ok',     conf:95, score:0.31, bead:3.0, convex:1.5,
   p:{'크레이터 균열':17,'기공':11,'오버랩':8,'과용입':6,'융합 불량':4,'언더컷':3,'과볼록':2,'스패터':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0917', date:'2026-08-28', time:'05:48', line:'B라인', proc:'1', st:'ok',     conf:95, score:0.29, bead:3.2, convex:1.4,
   p:{'융합 불량':28,'오버랩':24,'과용입':15,'크레이터 균열':9,'과볼록':4,'언더컷':2,'용락':1,'기공':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0916', date:'2026-08-27', time:'23:51', line:'A라인', proc:'3', st:'ok',     conf:97, score:0.19, bead:4.1, convex:1.7,
   p:{'스패터':30,'과볼록':20,'오버랩':11,'융합 불량':9,'과용입':6,'기공':5,'크레이터 균열':2,'용락':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0915', date:'2026-08-27', time:'23:22', line:'A라인', proc:'1', st:'ok',     conf:94, score:0.3, bead:3.2, convex:1.1,
   p:{'과볼록':27,'과용입':23,'융합 불량':20,'오버랩':17,'용락':11,'스패터':8,'크레이터 균열':4,'기공':3,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0914', date:'2026-08-27', time:'21:03', line:'B라인', proc:'3', st:'ok',     conf:95, score:0.26, bead:3.7, convex:1.4,
   p:{'스패터':17,'과볼록':9,'용락':7,'융합 불량':5,'크레이터 균열':3,'기공':2,'과용입':1,'오버랩':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0913', date:'2026-08-27', time:'14:00', line:'B라인', proc:'1', st:'ok',     conf:87, score:0.17, bead:3.3, convex:1.5,
   p:{'크레이터 균열':31,'기공':23,'과볼록':17,'스패터':15,'과용입':13,'융합 불량':9,'오버랩':7,'언더컷':5,'용락':4}, notify:false, read:true, memo:null},
  {id:'W-0912', date:'2026-08-27', time:'12:36', line:'B라인', proc:'1', st:'ok',     conf:94, score:0.19, bead:3.8, convex:1.7,
   p:{'오버랩':36,'과용입':23,'스패터':20,'과볼록':14,'언더컷':7,'크레이터 균열':5,'융합 불량':2,'기공':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0911', date:'2026-08-27', time:'11:56', line:'B라인', proc:'3', st:'ok',     conf:97, score:0.21, bead:3.8, convex:0.9,
   p:{'용락':13,'과볼록':8,'크레이터 균열':6,'기공':3,'언더컷':2,'융합 불량':1,'과용입':1,'스패터':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0910', date:'2026-08-27', time:'11:05', line:'A라인', proc:'1', st:'ok',     conf:89, score:0.21, bead:3.8, convex:1.7,
   p:{'스패터':18,'용락':16,'과볼록':10,'오버랩':5,'과용입':3,'융합 불량':1,'크레이터 균열':1,'언더컷':1,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-0909', date:'2026-08-27', time:'10:01', line:'A라인', proc:'2', st:'ok',     conf:90, score:0.09, bead:3.4, convex:1.7,
   p:{'스패터':29,'용락':21,'과볼록':15,'과용입':10,'융합 불량':8,'크레이터 균열':6,'오버랩':4,'기공':2,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0908', date:'2026-08-27', time:'09:52', line:'A라인', proc:'2', st:'ok',     conf:88, score:0.31, bead:3.4, convex:1.2,
   p:{'크레이터 균열':18,'용락':14,'기공':11,'언더컷':9,'과용입':5,'융합 불량':3,'과볼록':1,'오버랩':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0907', date:'2026-08-27', time:'09:13', line:'A라인', proc:'3', st:'ok',     conf:91, score:0.12, bead:3.3, convex:1.9,
   p:{'언더컷':23,'오버랩':15,'융합 불량':12,'과볼록':6,'크레이터 균열':3,'스패터':2,'기공':1,'과용입':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0906', date:'2026-08-27', time:'06:24', line:'B라인', proc:'2', st:'ok',     conf:90, score:0.26, bead:3.5, convex:1.3,
   p:{'기공':24,'스패터':17,'오버랩':11,'언더컷':7,'과볼록':4,'과용입':3,'크레이터 균열':2,'융합 불량':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0905', date:'2026-08-26', time:'23:37', line:'B라인', proc:'3', st:'ok',     conf:86, score:0.3, bead:3.1, convex:1.4,
   p:{'오버랩':30,'기공':21,'언더컷':17,'용락':14,'과용입':8,'크레이터 균열':6,'융합 불량':5,'과볼록':3,'스패터':2}, notify:false, read:true, memo:null},
  {id:'W-0904', date:'2026-08-26', time:'19:52', line:'A라인', proc:'2', st:'ok',     conf:91, score:0.09, bead:3.5, convex:1.3,
   p:{'스패터':34,'과볼록':18,'용락':13,'기공':9,'과용입':6,'크레이터 균열':2,'오버랩':1,'융합 불량':1,'언더컷':1}, notify:false, read:true, memo:null},
  {id:'W-0903', date:'2026-08-26', time:'17:40', line:'A라인', proc:'2', st:'ok',     conf:89, score:0.16, bead:3.2, convex:1.3,
   p:{'과볼록':38,'스패터':29,'언더컷':21,'용락':11,'과용입':9,'융합 불량':6,'크레이터 균열':3,'오버랩':1,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-0902', date:'2026-08-26', time:'14:01', line:'B라인', proc:'1', st:'ok',     conf:93, score:0.27, bead:3.9, convex:1.5,
   p:{'기공':30,'스패터':20,'과용입':13,'융합 불량':7,'크레이터 균열':4,'과볼록':2,'오버랩':1,'언더컷':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0901', date:'2026-08-26', time:'11:10', line:'A라인', proc:'2', st:'ok',     conf:90, score:0.09, bead:3.2, convex:1.3,
   p:{'오버랩':23,'과볼록':17,'용락':9,'기공':8,'언더컷':5,'스패터':3,'융합 불량':2,'크레이터 균열':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0900', date:'2026-08-26', time:'02:52', line:'A라인', proc:'3', st:'ok',     conf:88, score:0.21, bead:3.9, convex:1.8,
   p:{'과볼록':26,'크레이터 균열':14,'오버랩':10,'언더컷':6,'스패터':3,'용락':1,'기공':1,'융합 불량':1,'과용입':1}, notify:false, read:true, memo:null},
  {id:'W-0899', date:'2026-08-25', time:'22:21', line:'B라인', proc:'1', st:'ok',     conf:97, score:0.17, bead:3.5, convex:1.2,
   p:{'크레이터 균열':25,'과볼록':10,'스패터':6,'과용입':5,'용락':3,'기공':1,'융합 불량':1,'언더컷':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0898', date:'2026-08-25', time:'21:45', line:'A라인', proc:'1', st:'ok',     conf:90, score:0.1, bead:3.1, convex:1.9,
   p:{'스패터':31,'언더컷':26,'크레이터 균열':18,'용락':10,'과볼록':3,'과용입':2,'기공':1,'오버랩':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0897', date:'2026-08-25', time:'20:14', line:'B라인', proc:'1', st:'ok',     conf:86, score:0.28, bead:3.5, convex:1.7,
   p:{'과볼록':16,'용락':10,'기공':6,'크레이터 균열':4,'과용입':2,'언더컷':1,'융합 불량':1,'오버랩':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0896', date:'2026-08-25', time:'17:22', line:'B라인', proc:'2', st:'ok',     conf:94, score:0.29, bead:3.7, convex:1.4,
   p:{'크레이터 균열':16,'과볼록':9,'언더컷':6,'용락':5,'과용입':3,'스패터':2,'오버랩':1,'기공':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0895', date:'2026-08-25', time:'16:44', line:'A라인', proc:'2', st:'ok',     conf:89, score:0.15, bead:3.3, convex:1.8,
   p:{'언더컷':41,'오버랩':27,'크레이터 균열':22,'기공':9,'융합 불량':7,'과볼록':3,'과용입':2,'스패터':1,'용락':1}, notify:false, read:true, memo:null},
  {id:'W-0894', date:'2026-08-25', time:'15:43', line:'A라인', proc:'2', st:'ok',     conf:86, score:0.3, bead:3.5, convex:1.7,
   p:{'스패터':36,'융합 불량':29,'크레이터 균열':25,'과용입':19,'기공':10,'과볼록':8,'용락':3,'언더컷':2,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0893', date:'2026-08-25', time:'09:59', line:'A라인', proc:'3', st:'ok',     conf:93, score:0.22, bead:4.2, convex:1.9,
   p:{'스패터':25,'오버랩':18,'크레이터 균열':11,'융합 불량':7,'과볼록':6,'용락':4,'과용입':3,'언더컷':2,'기공':1}, notify:false, read:true, memo:null},
  {id:'W-0892', date:'2026-08-25', time:'09:54', line:'B라인', proc:'1', st:'ok',     conf:95, score:0.12, bead:3.9, convex:1.6,
   p:{'용락':38,'언더컷':18,'과볼록':15,'크레이터 균열':10,'스패터':6,'기공':5,'과용입':3,'오버랩':1,'융합 불량':1}, notify:false, read:true, memo:null},
  {id:'W-0891', date:'2026-08-25', time:'06:49', line:'B라인', proc:'2', st:'ok',     conf:90, score:0.11, bead:3.2, convex:1.8,
   p:{'언더컷':30,'용락':13,'오버랩':7,'기공':6,'융합 불량':3,'과용입':2,'스패터':1,'과볼록':1,'크레이터 균열':1}, notify:false, read:true, memo:null},
  {id:'W-0890', date:'2026-08-25', time:'06:29', line:'A라인', proc:'2', st:'ok',     conf:90, score:0.15, bead:4.0, convex:1.7,
   p:{'융합 불량':28,'과용입':17,'용락':6,'스패터':4,'크레이터 균열':3,'언더컷':2,'기공':1,'과볼록':1,'오버랩':1}, notify:false, read:true, memo:null},
  {id:'W-0889', date:'2026-08-25', time:'06:15', line:'A라인', proc:'3', st:'ok',     conf:94, score:0.23, bead:4.0, convex:1.0,
   p:{'기공':33,'크레이터 균열':20,'과볼록':12,'언더컷':9,'오버랩':7,'용락':5,'과용입':3,'융합 불량':1,'스패터':1}, notify:false, read:true, memo:null},
  {id:'W-0888', date:'2026-08-25', time:'01:22', line:'A라인', proc:'1', st:'ok',     conf:94, score:0.17, bead:3.3, convex:1.7,
   p:{'언더컷':31,'기공':22,'과용입':9,'용락':7,'오버랩':5,'융합 불량':3,'과볼록':2,'스패터':1,'크레이터 균열':1}, notify:false, read:true, memo:null}
];

// 이전 조치 내용 (결함 종류별 과거 기록) — 최소 1건, 최대 3건
// [v4-2] 추천 조치 후보 (설정값 제외)
var PAST_REC = {'스패터':'토치 각도·CTWD 재조정','기공':'모재 표면 유분 제거 · 실드가스 노즐 청소','과용입':'루트 갭 재측정 · 지그 재고정','언더컷':'토치 각도 보정 · 위빙 폭 축소'};
var PAST = {
  '스패터': [
    {sim:94, t:'토치 각도·CTWD 재조정 후 재용접 — 이후 같은 라인 재발 없음', tags:['K-001','SIMILAR']},
    {sim:91, t:'가스 유량 18 → 20L/min 상향 후 재용접 — 뒤 3건 정상', tags:['W-1031','08-28 · A라인']},
    {sim:87, t:'같은 라인 앞 3건 함께 재검사 — 2건에서 동일 결함 확인', tags:['W-0987','08-14 · A라인']}
  ],
  '기공': [
    {sim:93, t:'가스 유량 상향 + 모재 표면 유분 제거 후 재용접', tags:['K-002','SIMILAR']},
    {sim:88, t:'토치 실드가스 노즐 청소 — 이후 5건 정상', tags:['W-1019','08-21 · A라인']}
  ],
  '과용입': [
    {sim:92, t:'용접 전류 10A 하향 후 재용접 — 용입 깊이 기준 내 복귀', tags:['K-004','SIMILAR']},
    {sim:85, t:'용접 속도 상향으로 입열량 조정', tags:['W-1002','08-11 · B라인']}
  ],
  '언더컷': [
    {sim:90, t:'토치 각도 보정 + 위빙 폭 축소 후 재용접', tags:['K-005','SIMILAR']}
  ]
};

(function(){
  var ST = {
    ok:   {name:'정상',      dot:'#65d69a', fg:'#82e3b0', bg:'#1d3026', bd:'#355947', line:'#65d69a', soft:'#1c2721'},
    ng:   {name:'결함',      dot:'#ff8077', fg:'#ff9b93', bg:'#352522', bd:'#663e39', line:'#ff8077', soft:'#2a211f'},
    hold: {name:'판단 보류', dot:'#efb858', fg:'#f2c777', bg:'#332c1f', bd:'#625036', line:'#efb858', soft:'#29251e'}
  };
  RECORDS.forEach(function(r){ r.model = r.st; if (r.memo) r.st = r.memo.judge==='정상' ? 'ok' : (r.memo.judge==='결함' ? 'ng' : 'hold'); });
  // 이력 화면 이름 — 팀 확정 후 이 한 줄만 바꾸면 전부 반영됩니다 ('검사 이력' / '판정 이력')
  var TERM_HISTORY = '판정 이력';
  var START = 'W-1056';   // 로그인 전 기본값 — 로그인 후에는 담당 공정 큐 맨 앞으로 이동
  var cur = START;
  window.AUTH_HOOKS = window.AUTH_HOOKS || [];
  function pad(n){ return (n<10?'0':'')+n; }
  function stampNow(){ var d=new Date(); return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate())+' '+pad(d.getHours())+':'+pad(d.getMinutes()); }
  function who(){ var u=window.AUTH_USER; return u ? u.no+' '+u.name : '-'; }
  function where(r){ return r.line+' '+r.proc+'공정'; }
  // 접근 범위: 관리자 = 전체, 작업자 = 담당 라인·공정만 (R-04)
  function inScope(r){ var u=window.AUTH_USER; if(!u||u.role==='admin') return true; var sc=u.scope[r.line[0]]; return !!sc && sc.indexOf(r.proc)>=0; }
  function SCOPED(){ return RECORDS.filter(inScope); }
  // TASK(S-10): 모델 결과가 결함·보류인 건만. 해제 = 조치 저장 ① 또는 일방향 확인 ②
  function taskState(r){ return r.memo ? '조치 완료' : (r.confirmed ? '확인됨' : '새 알림'); }
  // 확인 필요 작업 · TASK 미처리(새 알림+확인됨) · 판정 이력 「판정 전」이 모두 이 집합 — 조치 저장으로만 빠짐
  function queue(){ return SCOPED().filter(function(r){ return window.AUTH_USER?.role==='admin' ? !!r.callAdmin&&!r.callAdmin.completed : r.model!=='ok' && !r.memo; })
                             .sort(function(a,b){ return a.id < b.id ? -1 : 1; }); }
  window.inScope = inScope; window.taskState = taskState;
  // 알림음 2종(FR-11): 정상 = 딩↑동 벨(F) / 결함·보류 = 880 사각파 3회(U2), 설정에서 끄면 안 울림
  function beep(kind){ if(window.AUTH_USER && window.AUTH_USER.role === 'admin') return; if(environment.soundOn && !environment.soundOn()) return;
    try{
      var AC = window.AudioContext||window.webkitAudioContext; if(!AC) return; var ac = beep.ac && beep.ac.state !== 'closed' ? beep.ac : (beep.ac = new AC()); if(ac.state === 'suspended') ac.resume();
      var t = ac.currentTime;
      if(kind==='ok'){ [[0,784,.45,1.1],[0,1568,.108,.55],[.3,1047,.55,1.3],[.3,2094,.132,.65]].forEach(function(n){ var o=ac.createOscillator(), g=ac.createGain(), s=t+n[0]; o.type='sine'; o.frequency.value=n[1]; g.gain.setValueAtTime(0.0001,s); g.gain.exponentialRampToValueAtTime(n[2],s+0.01); g.gain.exponentialRampToValueAtTime(0.0001,s+n[3]); o.connect(g); g.connect(ac.destination); o.start(s); o.stop(s+n[3]+0.05); }); return; }
      var n = ac.sampleRate*0.6, buf = ac.createBuffer(2, n, ac.sampleRate);
      for(var c=0;c<2;c++){ var d = buf.getChannelData(c); for(var i=0;i<n;i++) d[i] = (Math.random()*2-1)*Math.pow(1-i/n,3); }
      var verb = ac.createConvolver(), wet = ac.createGain(); verb.buffer = buf; wet.gain.value = 0.25; verb.connect(wet); wet.connect(ac.destination);
      [0, 0.2, 0.4].forEach(function(off){
        var o = ac.createOscillator(), g = ac.createGain(), s = t+off;
        o.type = 'square'; o.frequency.value = 880;
        g.gain.setValueAtTime(0, s); g.gain.linearRampToValueAtTime(0.6, s+0.004); g.gain.setValueAtTime(0.6, s+0.091); g.gain.exponentialRampToValueAtTime(0.0001, s+0.31);
        o.connect(g); g.connect(ac.destination); g.connect(verb); o.start(s); o.stop(s+0.33);
      });
    }catch(e){}
  }
  var img = 1, NIMG = environment.api ? 1 : 5;
  var $ = function(id){ return document.getElementById(id); };
  var rec = function(id){ for (var i=0;i<RECORDS.length;i++) if (RECORDS[i].id===id) return RECORDS[i]; return null; };
  function sorted(r){
    return Object.keys(r.p).map(function(k){ return [k, r.p[k]]; }).sort(function(a,b){ return b[1]-a[1]; });
  }
  function overCount(r){ var n=0; for (var k in r.p) if (r.p[k] >= CUT) n++; return n; }
  function md(d){ var p = d.split('-'); return (+p[1]) + '/' + (+p[2]); }

  // ---------- 확률 막대 ----------
  function bars(list, color, size){
    var big = size !== 'sm';
    var h = big ? 11 : 13, nameW = big ? 66 : 74, valW = big ? 42 : 34;
    var out = '', cut = false;
    list.forEach(function(row){
      var over = row[1] >= CUT;
      if (!over && !cut && size==='sm'){ out += '<div style="height:1px; background:var(--divider); margin:3px 0;"></div>'; cut = true; }
      var c  = over ? color : '#a0a0a0';
      var fg = over ? '#e5e7eb' : '#a0a0a0';
      var w  = over ? '600' : '400';
      out += '<div style="display:flex; align-items:center; gap:'+(big?12:9)+'px;">'
          +  '<span style="width:'+nameW+'px; font-size:'+(big?14:12)+'px; color:'+fg+'; font-weight:'+(over?'700':'400')+'; letter-spacing:-0.01em;">'+row[0]+'</span>'
          +  '<div style="position:relative; flex:1; height:'+h+'px; background:var(--surface); border:1px solid var(--border);">'
          +    '<div style="position:absolute; top:0; bottom:0; left:0; width:'+row[1]+'%; background:'+c+';"></div>'
          +    '<div style="position:absolute; top:-4px; bottom:-4px; left:'+CUT+'%; width:2px; background:var(--ink);"></div>'
          +  '</div>'
          +  '<span class="mono" style="width:'+valW+'px; text-align:right; font-size:'+(big?15:13)+'px; color:'+fg+'; font-weight:'+(over?'700':'400')+';">'+row[1]+'%</span>'
          +  '</div>';
    });
    return out;
  }


  // ---------- [v7] 반달 게이지 ----------
  // 결함 확률은 다중 라벨(독립값)이라 하나의 원을 나누는 파이차트는 쓸 수 없다.
  // 결함마다 0~100% 반원 게이지를 따로 그리고, 80% 지점에 판단 기준 눈금을 찍는다.
  function arcs(list, color){
    var W = 142, H = 86, CX = 71, CY = 72, R = 53, SW = 12;
    var LEN = Math.PI * R;
    var d = 'M ' + (CX - R) + ' ' + CY + ' A ' + R + ' ' + R + ' 0 0 1 ' + (CX + R) + ' ' + CY;
    var out = '<div class="probability-gauges">';
    list.forEach(function(row){
      var over = row[1] >= CUT;
      var c  = over ? color : 'var(--disabled)';
      var fg = over ? 'var(--ink)' : 'var(--muted)';
      var v  = LEN * row[1] / 100;
      var th = (180 - CUT * 1.8) * Math.PI / 180;
      var r1 = R - SW / 2 - 3, r2 = R + SW / 2 + 3;
      out += '<div style="flex:1; display:flex; flex-direction:column; align-items:center; gap:4px;">'
          +   '<svg width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + row[0] + ' ' + row[1] + '퍼센트">'
          +     '<path d="' + d + '" fill="none" stroke="#2b3746" stroke-width="' + SW + '" stroke-linecap="butt"/>'
          +     '<path d="' + d + '" fill="none" stroke="' + c + '" stroke-width="' + SW + '" stroke-linecap="butt"'
          +       ' stroke-dasharray="' + v.toFixed(1) + ' ' + (LEN - v + 1).toFixed(1) + '"/>'
          +     '<line x1="' + (CX + r1 * Math.cos(th)).toFixed(1) + '" y1="' + (CY - r1 * Math.sin(th)).toFixed(1) + '"'
          +       ' x2="' + (CX + r2 * Math.cos(th)).toFixed(1) + '" y2="' + (CY - r2 * Math.sin(th)).toFixed(1) + '"'
          +       ' stroke="#e5e7eb" stroke-width="2"/>'
          +     '<text x="' + CX + '" y="' + (CY - 6) + '" text-anchor="middle" font-family="IBM Plex Mono,monospace"'
          +       ' font-size="23" font-weight="' + (over ? '700' : '400') + '" fill="' + fg + '">' + row[1] + '%</text>'
          +   '</svg>'
          +   '<span style="font-size:16px; font-weight:' + (over ? '700' : '400') + '; color:' + fg + ';">' + row[0] + '</span>'
          + '</div>';
    });
    return out + '</div>';
  }

  // ---------- 판정 카드 ----------
  function renderCard(){
    var r = rec(cur), s = ST[r.model], top3 = sorted(r).slice(0,3), n = overCount(r);
    var headingStyle = r.memo ? ST[r.st] : s;
    var headingText = r.memo ? '최종 판정 · '+r.memo.judge : s.name;
    var note = r.model==='ok'   ? '알림 없이 이력 저장 &middot; 사람이 할 일 없음'
             : r.model==='ng'   ? '<strong>기준 초과 '+n+'건</strong> &mdash; AI가 결함으로 분석했습니다'
             : '<strong>'+n+'건이 동시에 기준을 넘어</strong> 모델이 하나로 좁히지 못했습니다';
    var head = r.model==='ok' ? '기준을 넘은 결함 0건 &mdash; 상위 3건'
             : r.model==='ng' ? '기준 초과 '+n+'건 &mdash; 상위 3건'
             : '기준 초과 '+n+'건 &mdash; 상위 3건 모두 높음';
    $('card').style.border = '2px solid ' + s.line;
    $('card').innerHTML =
      '<div style="padding:16px 18px; background:'+headingStyle.bg+'; border-bottom:1px solid '+headingStyle.bd+'; display:flex; align-items:center; justify-content:space-between;">'
      + '<div style="display:flex; align-items:center; gap:9px;">'
      +   '<span style="width:13px; height:13px; border-radius:50%; background:'+headingStyle.dot+';"></span>'
      +   '<span style="font-size:23px; font-weight:700; color:'+headingStyle.fg+'; letter-spacing:0.02em;">'+headingText+'</span>'
      + '</div>'
      + '<div style="display:flex; align-items:center; gap:14px;">'
      +   '<span class="btn2 hit" data-act="detail"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#e5e7eb" stroke-width="1.8"><path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z"></path><circle cx="12" cy="12" r="3"></circle></svg>상세 보기</span>'
      + '</div></div>'
      + '<div style="padding:16px 18px; display:flex; flex-direction:column; gap:12px;">'
      +   '<div style="font-size:15px; font-weight:600;">'+head+'</div>'
      +   bars(top3, s.dot, 'lg')
      +   '<div style="text-align:right; font-size:15px; color:var(--muted);">막대 위 눈금 = 표시 기준 '+CUT+'%</div>'
      +   '<div class="hit" data-act="probs" style="border:1.5px solid var(--secondary); padding:8px 10px; display:flex; justify-content:space-between; align-items:center;">'
      +     '<span style="font-size:15px;">전체 결함 9종 확률 보기</span><span style="font-size:15px; color:var(--secondary);">▾</span></div>'
      + '</div>'
      + '<div style="padding:12px 18px; border-top:1px solid '+s.bd+'; background:'+s.soft+'; font-size:15px; color:'+s.fg+'; line-height:1.5;">'+note+'</div>';
  }

  // ---------- 최근 판정 (옆 패널) ----------
  function renderLog(){
    var out = '';
    SCOPED().slice(0,5).forEach(function(r){
      var s = ST[r.st], on = r.id === cur;
      out += '<div class="rowhit" data-go="'+r.id+'" style="display:flex; align-items:center; gap:7px; padding:12px 12px 12px '+(on?'11':'14')+'px; border-bottom:1px solid var(--surface);'
          + ' background:'+s.bg+';'  + '">'
          + '<span style="width:11px; height:11px; border-radius:50%; background:'+s.dot+'; flex-shrink:0;"></span>'
          + '<span style="width:66px; flex-shrink:0; font-size:16px; color:'+s.fg+'; font-weight:'+(on?'700':'600')+';">'+s.name+'</span>'
          + '<span class="mono" style="width:80px; flex-shrink:0; font-size:16px; font-weight:'+(on?'700':'500')+';">'+r.id+'</span>'
          + '<span style="width:70px; flex-shrink:0; font-size:15px; white-space:nowrap; '+actStyle(actOf(r))+'">'+actOf(r)+'</span>'
          + '<span style="flex:1; min-width:8px;"></span>'
          + '<span class="mono" style="font-size:15px; color:var(--disabled); flex-shrink:0;">'+md(r.date)+'</span>'
          + '<span class="mono" style="font-size:16px; color:'+(on?'var(--secondary)':'var(--muted)')+'; flex-shrink:0;">'+r.time+'</span>'
          + (on ? '<span style="font-size:15px; color:#222d3b; background:var(--secondary); padding:2px 6px; flex-shrink:0;">현재</span>'
                : '<span style="width:26px; height:22px; border:1px solid var(--secondary); background:#222d3b; display:inline-flex; align-items:center; justify-content:center; flex-shrink:0;"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#dfdfdf" stroke-width="1.7"><path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z"></path><circle cx="12" cy="12" r="3"></circle></svg></span>')
          + '</div>';
    });
    $('log').innerHTML = out;
    $('logCount').textContent = '최근 5건 · 최신순';
    var on = $('log').querySelector('[data-go="'+cur+'"]');
    if (on) on.scrollIntoView({block:'nearest'});
  }

  // ---------- 하단 바 ----------
  function renderBar(){
    var r = rec(cur);
    var auto = (r.st === 'ok' && !r.memo);
    if (auto) closeJudge(); else $('judgePanel').hidden = false;
    // 관리자 호출(FR-27): 요청됨 표시만 — 접수·완료 방식은 B-9 미정
    $('hCall').innerHTML = r.callAdmin
      ? '<span style="border:1px solid var(--disabled); color:var(--disabled); padding:5px 12px; font-size:15px; cursor:default;">관리자 호출 요청됨 · '+r.callAdmin.at.slice(11)+'</span>'
      : '<span class="ghost hit" data-act="call" style="border:1px solid var(--secondary); padding:5px 12px; font-size:15px;">관리자 호출</span>';
    $('bar').innerHTML = '';
  }

  // ---------- 알림 ----------
  // Resolve the operator from the shift covering this work's time and process.
  // Live mode: filled from /api/shifts by the workers block below.
  var apiShifts=[];
  function taskOrigin(r){
    var shifts=[];if(environment.api)shifts=apiShifts;else try{shifts=JSON.parse(sessionStorage.getItem('wd82_shifts')||'[]');}catch{}
    if(!Array.isArray(shifts))shifts=[];
    var at=new Date(r.date+'T'+r.time).getTime();
    var matching=shifts.filter(function(s){
      if(!s.scope?.[r.line[0]]?.includes(r.proc))return false;
      var start=new Date(s.date+'T'+s.start),end=new Date(s.date+'T'+s.end);
      if(s.overnight)end.setDate(end.getDate()+1);
      return at>=start.getTime()&&at<end.getTime();
    });
    var ids=[...new Set(matching.map(function(s){return s.no;}))];
    var el=document.createElement('span');
    if(!ids.length)el.textContent='작업 당시 근무 일정 미등록';
    else if(ids.length>1)el.textContent='작업 당시 담당자 확인 필요 · 근무 일정 중복';
    else {var u=(window.AUTH_SEED||[]).find(function(u){return u.no===ids[0];});el.textContent=(ids[0]===window.AUTH_USER?.no?'작업 당시 담당자: ':'이전 담당자: ')+(u?.name||ids[0]);}
    return el.innerHTML;
  }
  function renderNotify(){
    if(window.AUTH_USER?.role==='admin'){if(window.renderAdminCallNotifications)window.renderAdminCallNotifications();return;}
    var tasks = SCOPED().filter(function(r){ return r.model !== 'ok'; });
    var byState = function(st){ return tasks.filter(function(r){ return taskState(r)===st; }); };
    var fresh = byState('새 알림');
    var open = fresh.length + byState('확인됨').length; // 확인 필요 작업·판정 전과 같은 수
    $('badge').textContent = open;
    $('badge').style.display = open ? 'flex' : 'none';
    $('nfCount').textContent = '미처리 ' + open + ' · 새 알림 ' + fresh.length;
    var groups = [['미완료 작업', queue()], ['조치 완료', byState('조치 완료')]];
    var out = '';
    groups.forEach(function(g){
      if (!g[1].length) return;
      var head = g[0]==='미완료 작업' ? ST.ng.bg : '#2b3746';
      out += '<div style="padding:7px 14px; background:'+head+'; font-size:15px; font-weight:600; color:var(--secondary); border-bottom:1px solid var(--divider);">'
           + g[0] + ' ' + g[1].length + '건</div>';
      g[1].forEach(function(r){
        var s = ST[r.st], st = taskState(r), dim = !!r.memo;
        var top = sorted(r).slice(0,3);
        var sub = where(r) + ' · ' + (r.st==='hold' ? '기준 초과 '+overCount(r)+'건' : top[0][0]+' '+top[0][1]+'%');
        var right = st === '새 알림'
          ? '<span class="hit" data-confirm="'+r.id+'" title="확인 처리 (되돌릴 수 없음)" style="border:1px solid var(--secondary); color:var(--secondary); padding:3px 9px; font-size:15px; flex-shrink:0;">확인</span>'
          : '<span style="font-size:15px; color:var(--muted); flex-shrink:0;">'+(r.memo ? '조치 완료' : '확인 '+(r.confirmed.by||'').split(' ')[0])+'</span>';
        out += '<div class="rowhit" data-go="'+r.id+'" style="display:flex; align-items:center; gap:9px; padding:10px 14px; border-bottom:1px solid var(--surface);'
             + (dim ? ' opacity:0.6;' : ' border-left:3px solid '+s.line+';') + '">'
             + '<span style="width:9px; height:9px; border-radius:50%; background:'+s.dot+'; flex-shrink:0;"></span>'
             + '<div style="flex:1; min-width:0;">'
             +   '<div style="font-size:15px;"><strong style="color:'+s.fg+';">'+s.name+'</strong> <span class="mono" style="font-weight:600;">'+r.id+'</span></div>'
             +   '<div style="font-size:15px; color:var(--muted); margin-top:2px;">'+sub+'</div>'
             +   (!r.memo ? '<div class="mvp3-task-origin" style="font-size:13px;color:var(--muted);margin-top:5px">'+taskOrigin(r)+' · '+st+'</div>' : '')
             + '</div>'
             + '<span class="mono" style="font-size:15px; color:var(--muted); flex-shrink:0;">'+md(r.date)+' '+r.time+'</span>'
             + right
             + '</div>';
      });
    });
    $('nfBody').innerHTML = out || '<div style="padding:18px; text-align:center; font-size:15px; color:var(--disabled);">담당 공정에 TASK 없음</div>';
  }

  // ---------- 큐 배너 (S-03) ----------
  var qBanner = document.createElement('div'); qBanner.id = 'qBanner';
  qBanner.style.cssText = 'display:none; align-items:center; gap:14px; padding:10px 20px; margin:0 0 10px; background:var(--surface-soft); border:1px solid var(--border); font-size:15px; color:var(--secondary);';
  $('viewResult').insertBefore(qBanner, $('viewResult').children[1]);
  var needInline = document.createElement('section'); needInline.id = 'needInline'; needInline.className = 'need-check inline'; needInline.hidden = true;
  needInline.innerHTML = '<div class="need-head"><h2 style="margin:0;">확인 필요 작업<strong id="needInlineCount">0</strong></h2><span>결함·판단 보류 중 조치가 기록되지 않은 작업</span><style>#needFold{margin-left:auto; align-self:center; display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; border-radius:50%; color:#bcbcbb; cursor:pointer; transition:background .15s,color .15s;} #needFold:hover{background:rgba(255,255,255,.08); color:#f2c777;}</style><span id="needFold" class="hit" title="접기" aria-label="접기"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 15 12 9 18 15"/></svg></span></div><div class="need-list" id="needInlineList"></div><div style="display:flex; justify-content:flex-end; margin-top:10px;"><span id="needMore" class="hit" style="font-size:15px; color:var(--link); cursor:pointer;">더보기 &rarr;</span></div>';
  qBanner.after(needInline);
  var needOpen = false;
  function renderNeedInline(){
    var need = queue();
    $('needInlineCount').textContent = need.length;
    needInline.classList.toggle('clear', !need.length);
    $('needInlineList').innerHTML = need.map(function(r){
      return '<button class="need-row" data-go="'+r.id+'"><span class="dot '+r.st+'"></span><span class="id">'+r.id+'</span><span class="st '+r.st+'">'+ST[r.st].name+'</span><span class="wh">'+r.line+' '+r.proc+'공정 · '+r.time+' · '+taskState(r)+'</span><span class="go" aria-hidden="true">결과 보기 &rarr;</span></button>';
    }).join('') || '<p class="empty">확인 필요 작업 없음</p>';
  }
  qBanner.addEventListener('click', function(e){
    if (e.target.closest('[data-go]')) return;
    needOpen = !needOpen; renderBanner();
  });
  needInline.addEventListener('click', function(e){
    if (e.target.closest('#needFold')){ e.stopPropagation(); needOpen = false; renderBanner(); return; }
    if (e.target.closest('#needMore')){ e.stopPropagation(); needOpen = false; $('fJudge').value = '판정 전'; $('navHistory').click(); return; }
    var t = e.target.closest('[data-go]'); if (!t) return;
    e.stopPropagation(); needOpen = false; go(t.dataset.go);
  });
  function renderBanner(){
    var q = queue(), n = q.length;
    if (!n){ qBanner.style.display = 'none'; needInline.hidden = true; needOpen = false; return; }
    needInline.hidden = !needOpen; if (needOpen) renderNeedInline();
    var idx = q.findIndex(function(r){ return r.id === cur; }), isFront = idx >= 0;
    var prev = isFront && idx > 0 ? q[idx-1].id : null;
    var next = isFront ? (q[idx+1] && q[idx+1].id) : q[0].id;
    qBanner.style.display = 'flex';
    qBanner.innerHTML = '<span>'+(isFront ? '지금 처리 중 · <b>'+cur+'</b>' : '담당 공정에 처리할 건이 있습니다')+'</span>'
      + '<span style="color:'+ST.ng.fg+';">대기 <b>'+n+'</b>건</span>'
      + '<span style="flex:1;"></span>'
      + (prev ? '<span class="hit" data-go="'+prev+'" style="color:var(--link);">&larr; 이전</span>' : '<span style="color:var(--disabled); cursor:default;">&larr; 이전</span>')
      + '<span style="color:var(--divider);">|</span>'
      + (next ? '<span class="hit" data-go="'+next+'" style="color:var(--link);">다음 &rarr;</span>' : '<span style="color:var(--disabled); cursor:default;">다음 &rarr;</span>')
      ;
  }

  // ---------- 팝업 내용 ----------
  function renderPopups(){
    var r = rec(cur), s = ST[r.model], list = sorted(r), top3 = list.slice(0,3);

    $('pId').textContent = r.id;
    $('pRows').innerHTML = bars(list, s.dot, 'sm');

    $('dId').textContent = r.id;
    $('dSub').textContent = where(r) + ' · ' + r.date + ' ' + r.time;
    // ---- [v7] 요약 띠 ----
    var done = !!r.memo;
    var noteBg = done ? ST.ok.bg : ST.hold.bg, noteBd = done ? ST.ok.bd : ST.hold.bd;
    var noteFg = done ? ST.ok.fg : ST.hold.fg;
    $('dHero').innerHTML =
        '<div style="border:1.5px solid '+s.bd+'; background:'+s.bg+'; display:flex; align-items:stretch;">'
      +   '<div style="display:flex; align-items:center; gap:11px; padding:14px 20px;">'
      +     '<span style="width:14px; height:14px; border-radius:50%; background:'+s.dot+';"></span>'
      +     '<span style="font-size:28px; font-weight:700; color:'+s.fg+';">'+s.name+'</span></div>'
      +   '<div style="width:1px; background:'+s.bd+';"></div>'
      +   '<div style="flex:1; min-width:0; padding:11px 20px; display:flex; flex-direction:column; justify-content:center; gap:3px;">'
      +     '<span style="font-size:15px; color:var(--secondary);">주요 감지 결함</span>'
      +     '<span style="font-size:16px; font-weight:700; color:var(--ink);">'
      +       top3.map(function(t){ return t[0]+' <span class="mono" style="color:'+(t[1]>=CUT?s.fg:'var(--muted)')+';">'+t[1]+'%</span>'; }).join(' <span style="color:var(--disabled); font-weight:400;">·</span> ')
      +     '</span></div>'
      +   '<div style="display:flex; align-items:center; gap:11px; padding:12px 20px; background:'+noteBg+'; border-left:1.5px solid '+noteBd+';">'
      +     '<span style="width:22px; height:22px; border-radius:50%; background:'+noteFg+'; color:#222d3b; font-size:15px; font-weight:700; display:flex; align-items:center; justify-content:center; flex-shrink:0;">'+(done?'&#10003;':'!')+'</span>'
      +     '<span style="display:flex; flex-direction:column; gap:2px;">'
      +       '<span style="font-size:16px; font-weight:700; color:'+noteFg+';">'+(done?'작업자 판정 완료':'작업자 판정 미완료')+'</span>'
      +       '<span style="font-size:15px; color:var(--secondary);">'+(done?(r.memo.judge+' 확정 · '+r.memo.at):'최종 판단 후 조치해 주세요.')+'</span>'
      +     '</span></div>'
      + '</div>';

    // ---- [v7] 주요 감지 결함 (상위 3건) ----
    $('dOver').textContent = '기준 초과 ' + overCount(r) + '건 / 전체 9종';
    $('dTop3').innerHTML =
        '<div style="position:relative; margin-bottom:10px; text-align:right; font-size:15px; color:var(--muted);">판단 기준 '+CUT+'%</div>'
      + top3.map(function(t){
          var over = t[1] >= CUT;
          var c = over ? s.dot : 'var(--disabled)';
          var fg = over ? s.fg : 'var(--muted)';
          return '<div style="display:flex; align-items:center; gap:12px; padding:9px 0;">'
               +   '<span style="width:64px; flex-shrink:0; font-size:17px; font-weight:'+(over?'700':'400')+'; color:var(--ink);">'+t[0]+'</span>'
               +   '<div style="position:relative; flex:1; height:14px; background:var(--surface); border:1px solid var(--border);">'
               +     '<div style="position:absolute; top:0; bottom:0; left:0; width:'+t[1]+'%; background:'+c+';"></div>'
               +     '<div style="position:absolute; top:-5px; bottom:-5px; left:'+CUT+'%; width:0; border-left:2px dashed var(--ink);"></div>'
               +   '</div>'
               +   '<span class="mono" style="width:52px; text-align:right; font-size:22px; font-weight:'+(over?'700':'400')+'; color:'+fg+';">'+t[1]+'%</span>'
               + '</div>';
        }).join('');

    // ---- [v7] 채널 탭 ----
    renderTabs(r, s);

    $('dMeta').textContent = '이상 점수 ' + r.score.toFixed(2) + ' · 분석 시간 00:00:06 · 모델 v2.3.1 · 표시 기준 ' + CUT + '%';

    // 이전 조치 내용 — 상위 결함 이름으로 조회, 최대 3건
    var key = top3[0][0], past = PAST[key] || PAST['스패터'], pastKey = PAST[key] ? key : '스패터';
    $('dPastHead').innerHTML = '<strong style="color:var(--ink);">' + top3.map(function(t){ return t[0]+' '+t[1]+'%'; }).join(' &middot; ')
      + '</strong>와 비슷했던 과거 건에서 실제로 한 조치 &mdash; 가까운 순 <strong style="color:var(--ink);">'+past.length+'건</strong>'
      + '<br>추천 조치 후보 &middot; <strong style="color:var(--ink);">'+PAST_REC[PAST[key] ? key : '스패터']+'</strong> <span style="color:var(--rag-muted);">(설정값 추천 없음)</span>';
    // [시도3차] 라벨·값 표 형식 — 내용은 그대로, 배치만 바꿈
    function pastRow(label, value, chip){
      return '<div style="display:flex; gap:12px; padding:2px 0;">'
           +   '<span style="width:64px; flex-shrink:0; font-size:15px; color:var(--rag-muted);">'+label+'</span>'
           +   '<span style="flex:1; min-width:0; font-size:16px; color:var(--ink);'+(chip?' font-weight:600;':'')+'">'+value+'</span>'
           + '</div>';
    }
    $('dMore').innerHTML = '과거 기록 &middot; 참고용';
    $('dPast').innerHTML = past.map(function(x, i){
      var head = x.t, result = '';
      var sp = x.t.split(' — ');
      if (sp.length > 1){ head = sp[0]; result = sp.slice(1).join(' — '); }
      var side = ['유사도 '+x.sim+'%'], rows = '';
      x.tags.forEach(function(g){
        if (/^W-\d+/.test(g))            rows += pastRow('사례 ID', '<span class="mono">'+g+'</span>');
        else if (/^\d{2}-\d{2}/.test(g)) rows += pastRow('발생 일시', '<span class="mono">'+g+'</span>');
        else if (/^K-\d+/.test(g)) side.push('<span class="hit" data-know="'+g+'" style="cursor:pointer; text-decoration:underline;">현장 지식 '+g+'</span>');
        else if (g === 'SIMILAR')    side.push('<span class="hit" data-similar="'+pastKey+'" style="cursor:pointer; text-decoration:underline;">유사 조치 '+similarCount(pastKey)+'건</span>');
        else side.push(g);
      });
      if (result) rows += pastRow('결과',
        '<span style="background:'+ST.ok.bg+'; border:1px solid '+ST.ok.bd+'; color:'+ST.ok.fg+'; font-weight:600; padding:2px 8px;">'+result+'</span>');
      return '<div style="background:#222d3b; border:1px solid var(--divider); display:flex; gap:12px; padding:10px 12px;'+(i?' margin-top:7px;':'')+'">'
           +   '<span class="mono" style="font-size:16px; color:var(--rag-border); font-weight:700; flex-shrink:0;">0'+(i+1)+'</span>'
           +   '<div style="flex:1; min-width:0;">'
           +     '<div style="font-size:17px; font-weight:700; color:var(--ink); line-height:1.45; margin-bottom:5px;">'+head+'</div>'
           +     rows
           +   '</div>'
           +   (side.length ? '<div style="display:flex; flex-direction:column; gap:6px; flex-shrink:0; justify-content:flex-start;">'
                 + side.map(function(g){ return '<span class="hit" style="font-size:15px; color:var(--ink-2); background:#222d3b; border:1px solid var(--border); padding:5px 10px; white-space:nowrap; text-align:center;">'+g+'</span>'; }).join('')
                 + '</div>' : '')
           + '</div>';
    }).join('');

    // 조치 메모
    if (r.memo){
      var ms = r.memo.judge === '결함' ? ST.ng : (r.memo.judge === '정상' ? ST.ok : ST.hold);
      $('dMemo').innerHTML =
          '<div style="width:196px; border-right:1px solid var(--divider); padding:10px 12px; display:flex; flex-direction:column; gap:6px; flex-shrink:0;">'
        +   '<div style="display:flex; align-items:center; gap:7px;"><span style="width:9px; height:9px; border-radius:50%; background:'+ms.dot+';"></span>'
        +   '<span style="font-size:17px; font-weight:700; color:'+ms.fg+';">'+r.memo.judge+'</span>'
        +   '</div>'
        +   '<div class="mono" style="font-size:15px; color:var(--secondary);">'+r.memo.at+(r.memo.by ? ' · 작성 '+r.memo.by : '')+'</div>'
        +   '<div style="font-size:15px; color:var(--disabled); margin-top:auto;">'+confirmLine(r)+'</div>'
        + '</div>'
        + '<div style="flex:1; padding:10px 14px; min-width:0; display:flex; flex-direction:column;">'
        +   '<div style="font-size:17px; line-height:1.75;">'+r.memo.text+'</div>'
        +   '<div style="display:flex; align-items:center; gap:10px; margin-top:auto; padding-top:8px; border-top:1px dashed var(--divider);">'
        +     '<span class="mono" style="font-size:15px; color:var(--disabled);">'+r.memo.text.length+' / 200자</span>'
        +     '<span class="hit" data-act="dedit" style="font-size:15px; color:var(--ink-2); border-bottom:1px solid var(--disabled);">메모 수정</span></div>'
        + '</div>';
    } else if (r.st === 'ok') {
      $('dMemo').innerHTML =
          '<div style="width:196px; border-right:1px solid var(--divider); padding:10px 12px; display:flex; flex-direction:column; gap:6px; flex-shrink:0;">'
        +   '<div style="display:flex; align-items:center; gap:7px;"><span style="width:9px; height:9px; border-radius:50%; background:'+ST.ok.dot+';"></span>'
        +   '<span style="font-size:17px; font-weight:700; color:'+ST.ok.fg+';">정상</span>'
        +   '<span style="font-size:15px; color:var(--muted);">· 자동 확정</span></div>'
        +   '<div class="mono" style="font-size:15px; color:var(--secondary);">'+r.date+' '+r.time+'</div>'
        +   '<div style="font-size:15px; color:var(--disabled); margin-top:auto;">모델 판정 그대로 확정</div>'
        + '</div>'
        + '<div style="flex:1; padding:10px 14px; min-width:0; display:flex; flex-direction:column;">'
        +   '<div style="font-size:17px; line-height:1.75;">기준을 넘은 결함 0건. 사람 조치 없이 이력만 저장했습니다.</div>'
        +   '<div style="display:flex; align-items:center; gap:10px; margin-top:auto; padding-top:8px; border-top:1px dashed var(--divider);">'
        +     '<span class="mono" style="font-size:15px; color:var(--disabled);">시스템 자동 기록</span>'
        +   '</div>'
        + '</div>';
    } else {
      $('dMemo').innerHTML =
          '<div style="width:196px; border-right:1px solid var(--divider); padding:10px 12px; display:flex; flex-direction:column; gap:6px; flex-shrink:0;">'
        +   '<div style="display:flex; align-items:center; gap:7px;"><span style="width:9px; height:9px; border-radius:50%; background:var(--border);"></span>'
        +   '<span style="font-size:17px; font-weight:700; color:var(--disabled);">판정 전</span></div>'
        +   '<div class="mono" style="font-size:15px; color:var(--disabled);">' + r.date + ' ' + r.time + '</div>'
        +   '<div style="font-size:15px; color:var(--disabled-soft); margin-top:auto;">' + (r.st === 'ok' ? '정상 &mdash; 조치 불필요' : '사람 판정 대기') + '</div>'
        + '</div>'
        + '<div style="flex:1; padding:10px 14px; min-width:0; display:flex; flex-direction:column;">'
        +   '<div style="font-size:17px; line-height:1.75; color:var(--disabled);">남긴 메모 없음</div>'
        +   '<div style="display:flex; align-items:center; gap:10px; margin-top:auto; padding-top:8px; border-top:1px dashed var(--divider);">'
        +     '<span class="mono" style="font-size:15px; color:var(--disabled);">0 / 200자</span>'
        +     (r.st === 'ok' ? '' : '<span class="hit" data-act="dedit" style="font-size:15px; color:var(--ink-2); border-bottom:1px solid var(--disabled);">메모 남기기</span>')
        +   '</div>'
        + '</div>';
    }
    // v83: 상세 보기에서 판정 결과·조치 메모 바로 수정 (「조치 기록 수정」 → 편집, 「저장하기」 → 저장)
    var autoOk = r.st === 'ok' && !r.memo;
    $('dToJudge').style.display = autoOk ? 'none' : '';
    $('dToJudge').innerHTML = dEdit ? '저장하기' : (r.memo ? '조치 기록 수정' : '조치 기록하기');
    pick($('dVerdict'), ['정상','결함','추가 검사 필요'], r.memo ? r.memo.judge : (autoOk ? '정상' : null));
    $('dVerdict').classList.toggle('ro', autoOk);
    if (dEdit){
      var dv = r.memo && r.memo.text !== '(메모 없음)' ? r.memo.text : '';
      $('dMemo').lastElementChild.innerHTML =
          '<textarea id="dMemoTa" maxlength="200" placeholder="예) 기공 2건 확인. 가스 유량 18 → 20L/min 조정 후 재용접, 재검사 통과. (정식 명칭 사용)"'
        +   ' style="flex:1; width:100%; min-height:120px; border:1.5px solid var(--secondary); padding:10px 14px; font-size:15px; line-height:1.6; resize:none; outline:none;"></textarea>'
        + '<div style="display:flex; align-items:center; gap:10px; margin-top:8px;">'
        +   '<span id="dMemoCount" class="mono" style="font-size:15px; color:var(--disabled);">'+dv.length+' / 200자</span>'
        +   '<span style="font-size:15px; color:var(--muted); margin-left:auto;">작성자 '+who()+' · 저장 시각 자동 기록</span></div>';
      $('dMemoTa').value = dv;
      $('dMemoTa').addEventListener('input', function(){ $('dMemoCount').textContent = this.value.length + ' / 200자'; });
    }

    // 조치 기록 인라인 패널 — 조치 완료 건은 읽기 전용(「조치 기록 수정」으로 편집)
    $('judgePanel').classList.toggle('ro', !!r.memo);
    pick($('jVerdict'), ['정상','결함','추가 검사 필요'], r.memo ? r.memo.judge : null);
    $('jMemo').value = r.memo && r.memo.text !== '(메모 없음)' ? r.memo.text : '';
    $('jCount').textContent = $('jMemo').value.length + ' / 200';
    $('jStamp').innerHTML = '<span>대상 '+r.id+' · '+where(r)+'</span><span style="color:var(--muted);">작성자 '+who()+' · '+stampNow()+' 자동 기록</span>';
    jSnap = jVals();
    if(window.Mentor)window.Mentor.paint(r);

  }
  function ro(w){
    var c = w.charCodeAt(w.length-1);
    var jong = (c >= 0xAC00 && c <= 0xD7A3) ? (c - 0xAC00) % 28 : 0;
    return w + (jong ? '으로' : '로');
  }
  function confirmLine(r){
    var from = ST[r.model].name, to = r.memo.judge;
    return from === to ? '모델 판정 그대로 확정' : from + ' &rarr; ' + ro(to) + ' 확정';
  }
  function renderThumbs(){
    var main = '', view = '';
    for (var i=1; i<=NIMG; i++){
      var on = i === img;
      main += '<div class="hit" data-img="'+i+'" title="용접부 이미지 '+i+'" style="width:52px; height:40px; border:'
           +  (on ? '2px solid var(--ink)' : '1px solid var(--border)')
           +  '; background-image:repeating-linear-gradient(45deg,'+(on?'#e0e0e4 0 5px,#eeeef0 5px 10px':'#e9e9ec 0 5px,var(--surface) 5px 10px')+');"></div>';
      view += '<div class="hit" data-img="'+i+'" title="용접부 이미지 '+i+'" style="width:96px; height:70px; border:'
           +  (on ? '2px solid #222d3b' : '1px solid var(--muted)')
           +  '; background-image:repeating-linear-gradient(45deg,'+(on?'#5a5a62 0 6px,#6a6a72 6px 12px':'#4f4f57 0 6px,#5c5c64 6px 12px')+'); display:flex; align-items:flex-end; justify-content:flex-end;">'
           +  '<span class="mono" style="font-size:15px; color:'+(on?'#222d3b':'#a0a0a0')+'; padding:2px 4px;">'+i+'</span></div>';
    }
    $('thumbs').innerHTML = main;
    $('vThumbs').innerHTML = view;
    $('mainLabel').textContent = '용접부 이미지';
    var r = rec(cur);
    $('iLabel').textContent = r.id + ' · ' + r.line + ' · ' + r.date + ' ' + r.time;
    $('iBig').textContent = '용접부 이미지';
    var apiUrl = environment.api ? environment.api.imageUrl(r, img) : null;
    [[$('mainLabel'), $('mainLabel').parentElement], [$('iBig'), $('iBig').parentElement]].forEach(function(pair){
      var label = pair[0], box = pair[1]; if (!box) return;
      // 최종 HTML 의 .image-stage { background: … !important } 와 ::before/::after 자리표시 글자를 이기려면
      // 인라인도 !important 여야 하고, 가상 요소는 클래스로 꺼야 한다 (2026-10-19 확인)
      var root = box.getRootNode();
      if (root && !root.querySelector('#api-photo-style')) {
        var st = document.createElement('style'); st.id = 'api-photo-style';
        st.textContent = '.has-api-photo::before, .has-api-photo::after { content: none !important; }';
        (root.head || root).appendChild(st);
      }
      ['background-image', 'background-size', 'background-repeat', 'background-position', 'background-color'].forEach(function (p) { box.style.removeProperty(p); });
      if (apiUrl) {
        box.style.setProperty('background-image', 'url("' + apiUrl + '")', 'important');
        box.style.setProperty('background-size', 'contain', 'important');
        box.style.setProperty('background-repeat', 'no-repeat', 'important');
        box.style.setProperty('background-position', 'center', 'important');
        box.style.setProperty('background-color', '#222d3b', 'important');
      }
      box.classList.toggle('has-api-photo', !!apiUrl);
      label.style.display = apiUrl ? 'none' : '';
    });
  }
  function row2(a,b){
    return '<div style="display:flex; justify-content:space-between; font-size:15px; padding-top:6px; border-top:1px solid var(--surface);">'
         + '<span style="color:var(--muted);">'+a+'</span><span class="mono">'+b+'</span></div>';
  }
  function pick(el, labels, sel){
    el.innerHTML = labels.map(function(t){
      var on = t === sel;
      var c = t==='정상' ? ST.ok : (t==='결함' ? ST.ng : null);
      var bg = on ? (c ? c.bg : '#2b3444') : '#222d3b';
      var fg = on ? (c ? c.fg : '#f3f4f6') : '#e5e7eb';
      var bd = on ? (c ? c.line : '#dfdfdf') : '#5a6372';
      return '<span class="hit pickbtn" data-selected="'+on+'" style="--pb:'+bd+'; flex:1 1 0; min-width:0; text-align:center; border:1.5px solid '+bd+'; background:'+bg+'; color:'+fg+'; padding:11px 0; font-size:15px; font-weight:'+(on?'700':'400')+'; position:relative; z-index:'+(on?'1':'0')+'; margin-left:-1.5px;">'+t+'</span>';
    }).join('');
    [].forEach.call(el.querySelectorAll('.pickbtn'), function(b, i){
      b.addEventListener('click', function(e){ e.stopPropagation(); pick(el, labels, labels[i]); });
    });
  }


  // ---------- [v7] 채널 탭 ----------
  var dTab = 'img';
  function renderTabs(r, s){
    var TABS = [['img','이미지',''], ['audio','오디오','준비 중'], ['sensor','센서','준비 중']];
    $('dTabs').innerHTML = TABS.map(function(t){
      var on = t[0] === dTab;
      return '<div class="hit" data-dtab="'+t[0]+'" style="flex:1; min-height:42px; display:flex; align-items:center; justify-content:center; gap:7px;'
           + ' font-size:16px; font-weight:'+(on?'700':'400')+';'
           + ' background:'+(on?'var(--ink)':'var(--surface-soft)')+'; color:'+(on?'#222d3b':'var(--disabled)')+';'
           + ' border-right:1px solid var(--border);">'
           + t[1] + (on ? ' <span style="font-size:15px;">&#10003;</span>' : '')
           + (t[2] ? ' <span style="font-size:15px; color:var(--secondary); border:1px solid var(--border); background:#222d3b; padding:1px 6px;">'+t[2]+'</span>' : '')
           + '</div>';
    }).join('');

    if (dTab === 'img'){
      $('dTabBody').innerHTML =
          '<div style="flex:1; position:relative; min-height:128px; background-image:repeating-linear-gradient(45deg,#e9e9ec 0 6px,#f6f6f7 6px 12px);">'
        +   '<span id="dZoom" class="hit" style="position:absolute; top:10px; right:10px; width:30px; height:30px; border:1px solid var(--secondary); background:#222d3b; display:flex; align-items:center; justify-content:center;">'
        +     '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#bcbcbb" stroke-width="1.9"><circle cx="11" cy="11" r="7"></circle><path d="M16 16l5 5"></path></svg>'
        +   '</span></div>'
        ;
      // 상세 창 이미지 탭에도 실제 사진 — 자리표시 줄무늬 대신 (2026-10-19)
      try {
        var dBox = $('dTabBody').firstElementChild;
        var dUrl = environment.api && dBox ? environment.api.imageUrl(rec(cur), 1) : null;
        if (dUrl) {
          dBox.style.setProperty('background-image', 'url("' + dUrl + '")', 'important');
          dBox.style.setProperty('background-size', 'contain', 'important');
          dBox.style.setProperty('background-repeat', 'no-repeat', 'important');
          dBox.style.setProperty('background-position', 'center', 'important');
          dBox.style.setProperty('background-color', '#222d3b', 'important');
        }
      } catch (e) { console.warn('detail image', e); }
    } else {
      var nm = dTab === 'audio' ? '오디오 분석' : '센서 분석 · 실시간 그래프';
      $('dTabBody').innerHTML =
          '<div style="flex:1; min-height:128px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:8px; background:var(--surface-soft);">'
        +   '<span style="font-size:17px; font-weight:600; color:var(--muted);">'+nm+'</span>'
        +   '<span style="font-size:15px; color:var(--disabled);">2차 개발 예정 &mdash; 1차는 이미지 단일 채널로 판정</span></div>';
    }
  }

  // ---------- 화면 이동 ----------
  function go(id, quiet){
    if(window.Mentor)window.Mentor.beforeGo();
    var r = rec(id); if (!r) return;
    if (id !== cur) closeJudge();
    cur = id;
    $('hId').textContent = r.id;
    $('hSub').textContent = where(r) + ' · ' + r.date + ' ' + r.time;
    renderBanner();
    img = 1;
    renderCard(); renderLog(); renderBar(); renderNotify(); renderPopups(); renderThumbs();
    closeNotify();
    window.scrollTo(0,0);
  }

  // ---------- 오버레이 ----------
  var OVS = ['ovDetail','ovProbs','ovImage','ovArrive'];
  var zTop = 50;
  function open(id){
    var el = $(id);
    el.style.zIndex = ++zTop;          // 나중에 연 팝업이 항상 위로
    el.classList.add('on');
    closeNotify();
  }
  function close(id){ $(id).classList.remove('on'); }
  function closeTop(){
    var top = null, z = -1;
    OVS.forEach(function(id){
      var el = $(id);
      if (!el.classList.contains('on')) return;
      var v = +(el.style.zIndex || 50);
      if (v >= z){ z = v; top = id; }
    });
    if (top){
      close(top);
      return true;
    }
    if ($('notify').classList.contains('on')){ closeNotify(); return true; }
    return false;
  }
  function closeNotify(){ $('notify').classList.remove('on'); }
  function openJudge(){
    if (rec(cur).st === 'ok' && !rec(cur).memo) return; // 정상 자동 건은 조치 기록 없음
    $('judgePanel').hidden = false; $('judgePanel').classList.remove('ro'); closeNotify();
    $('judgePanel').scrollIntoView({ block:'nearest' }); $('jMemo').focus();
  }
  function closeJudge(){ $('judgePanel').hidden = true; }
  var dEdit = false;   // 상세 보기 편집 모드
  async function saveDetail(){
    var r = rec(cur), chosen = picked('dVerdict');
    if (!chosen){ alertLine('판정 결과를 먼저 선택하세요'); return; }
    if(!await window.Mentor.save(r,chosen,$('dMemoTa').value,'d'))return;
    dEdit = false;
    go(cur);window.Mentor.feedback('저장되었습니다');
  }


  function toggleProbabilities(trigger){
    var panel = trigger.nextElementSibling;
    if (panel && panel.classList.contains('all-defects')) {
      panel.remove(); trigger.setAttribute('aria-expanded','false'); return;
    }
    var r=rec(cur), s=ST[r.model];
    panel=document.createElement('div');panel.className='all-defects';
    panel.innerHTML='<p class="probability-note">결함별 독립 확률 · 표시 기준 '+CUT+'%</p>'+bars(sorted(r).slice(3),s.dot,'lg');
    trigger.insertAdjacentElement('afterend',panel);trigger.setAttribute('aria-expanded','true');
  }
  // ---------- 이벤트 ----------
  document.addEventListener('click', function(e){
    var t = e.target;
    var goEl = t.closest ? t.closest('[data-go]') : null;
    if (goEl){ e.stopPropagation(); go(goEl.dataset.go); return; }
    if (t.closest && t.closest('#dZoom')){ e.stopPropagation(); open('ovImage'); return; }
    var tb = t.closest ? t.closest('[data-dtab]') : null;
    if (tb){ e.stopPropagation(); dTab = tb.dataset.dtab; renderTabs(rec(cur), ST[rec(cur).st]); return; }
    var im = t.closest ? t.closest('[data-img]') : null;
    if (im){ e.stopPropagation(); img = +im.dataset.img; renderThumbs(); return; }
    var act = t.closest ? t.closest('[data-act]') : null;
    if (act){
      e.stopPropagation();
      if (act.dataset.act === 'detail'){ dEdit = false; renderPopups(); open('ovDetail'); }
      if (act.dataset.act === 'dedit'){
        if (!dEdit){ var keep = picked('dVerdict'); dEdit = true; renderPopups(); if (keep) pick($('dVerdict'), ['정상','결함','추가 검사 필요'], keep); $('dMemoTa').focus(); }
        else saveDetail();
      }
      if (act.dataset.act === 'probs') toggleProbabilities(act);
      if (act.dataset.act === 'judge'){ close('ovDetail'); openJudge(); }
      return;
    }
    if (t.closest && t.closest('#jCancel')){ e.stopPropagation(); go(cur, true); return; }
    if (t.closest && t.closest('[data-close]')){ e.stopPropagation(); closeTop(); return; }
    if (t.closest && t.closest('#notify')) { e.stopPropagation(); return; }
    closeNotify();
  });

  $('bell').addEventListener('click', function(e){ e.stopPropagation(); renderNotify(); $('notify').classList.toggle('on'); });
  function picked(id){ var v=null; [].forEach.call($(id).querySelectorAll('.pickbtn'), function(b){ if (b.dataset.selected==='true') v=b.textContent.trim(); }); return v; }
  function jVals(){ return JSON.stringify([picked('jVerdict'),$('jMemo').value,$('mentor-j-reason')?.value||'']); }
  var jSnap = null; var cancelApproved=false, cancelPrompt=false;
  // 조치 입력 중 이탈 확인 (NFR-14)
  document.addEventListener('click', function(e){
    if ($('judgePanel').hidden || !e.target.closest('#jCancel')) return;
    if(cancelApproved){cancelApproved=false;return;}if(jSnap !== null && jVals() !== jSnap){e.stopImmediatePropagation();e.preventDefault();if(cancelPrompt)return;cancelPrompt=true;window.FxAsk('작성 중인 조치 기록이 있습니다. 입력을 되돌릴까요?').then(ok=>{cancelPrompt=false;if(ok){cancelApproved=true;$('jCancel').click();}});}
  }, true);
  document.addEventListener('keydown', function(e){
    return; // v53: 패널 상시 표시 — Esc 닫기 없음
  }, true);
  // TASK 일방향 확인 스위치 (FR-25)
  $('nfBody').addEventListener('click', function(e){
    var b = e.target.closest('[data-confirm]'); if (!b) return;
    e.stopPropagation();
    var r = rec(b.dataset.confirm); if (!r || r.confirmed || r.memo) return;
    var q = queue(), wasFront = q.length && q[0].id === cur && r.id === cur;
    if (environment.api) environment.api.ack(r).catch(function(e){ alertLine(e.message); });
    r.confirmed = { by: who(), at: stampNow() };
    renderNotify(); renderLog();
    if (wasFront && queue().length) go(queue()[0].id); else renderBanner();
  });
  document.addEventListener('click', function(e){
    var b = e.target.closest('[data-act="call"]'); if (!b) return;
    e.stopPropagation();
    var r = rec(cur); if(r.callAdmin) return; r.callAdmin = { by: who(), at: stampNow() };
    if(window.prototypeSendAdminCall)window.prototypeSendAdminCall(r);
    renderBar(); alertLine('관리자에게 호출을 보냈습니다 · '+r.id+' '+where(r));
  });
  // 담당 공정이 둘 이상이면 판정 이력의 직전 건 다음 공정으로 — 1·2공정 교차 배치를 유지
  // 관리자는 담당이 전 라인이라 A1·A2·A3·B1·B2·B3을 차례로 순환
  function mySlots(u, admin){
    if (admin) return ['A1','A2','A3','B1','B2','B3'];
    var out = [];
    Object.keys(u.scope).forEach(function(l){ u.scope[l].forEach(function(p){ out.push(l+p); }); });
    return out;
  }
  function nextSlot(list){
    if (list.length < 2) return list[0];
    var last = RECORDS.filter(function(r){ return list.indexOf(r.line.charAt(0)+r.proc) >= 0; })[0];
    var i = last ? list.indexOf(last.line.charAt(0)+last.proc) : -1;
    return list[(i + 1) % list.length];
  }
  // 담당 외 공정 도착 — 같은 라인에서 담당이 아닌 공정. 담당이 전 공정이면(관리자) 해당 없음
  function otherSlot(u, admin){
    if (admin) return null;
    var line = Object.keys(u.scope)[0];
    var procs = ['1','2','3'].filter(function(p){ return u.scope[line].indexOf(p) < 0; });
    return procs.length ? nextSlot(procs.map(function(p){ return line+p; })) : null;
  }
  function slotText(slot){ return slot.charAt(0)+'라인 '+slot.slice(1)+'공정'; }
  // 다음 차례부터 시작하도록 담당 공정 목록을 회전
  function rotateSlots(list){
    var i = list.indexOf(nextSlot(list));
    return list.slice(i).concat(list.slice(0, i));
  }
  // 시연 항목마다 도착할 라인·공정을 앞에 표기 — 항목을 따라 1공정·2공정이 차례로 배치되어
  // 어느 항목을 고르면 어느 공정이 오는지 한눈에 보이게
  function labelDemo(){
    var u = window.AUTH_USER, admin = !u || u.role === 'admin';
    var rot = rotateSlots(mySlots(u, admin)), other = otherSlot(u, admin), k = 0;
    [].forEach.call($('demoArrive').querySelectorAll('[data-base]'), function(o){
      var slot = o.value === 'other' ? other : rot[k++ % rot.length];
      o.hidden = !slot;            // 담당 외 공정이 없는 계정에서는 항목 자체를 숨김
      if (!slot) return;
      o.dataset.slot = slot;
      o.textContent = slotText(slot) + ' · ' + o.dataset.base;
    });
  }
  // 시연: 새 결과 도착 → 큐 뒤에 추가 + 알림음 + 배너. 보고 있는 화면은 바꾸지 않음
  if (environment.api){
    $('demoArrive').innerHTML = '<option value="" hidden>시연 · 새 결과 도착 ▾</option>'
      + '<option value="arrive_ok">▶ 정상 1건 도착</option><option value="arrive_ng">▶ 결함 1건 도착</option>'
      + '<option value="start10">▶ 시작 — 10초마다 1건 (30건)</option><option value="start30">▶ 시작 — 30초마다 1건 (20건)</option>'
      + '<option value="start5">▶ 빠르게 — 5초마다 1건 (12건)</option><option value="stop">■ 정지</option>';
    var apiStatus = document.createElement('span'); apiStatus.id = 'apiStreamStatus'; apiStatus.className = 'mono';
    apiStatus.style.cssText = 'font-size:14px; margin-left:8px; white-space:nowrap; color:#9aa3b2;'; apiStatus.textContent = '○ 대기';
    $('demoArrive').insertAdjacentElement('afterend', apiStatus);
    var refreshStatus = function(){ environment.api.streamStatus().then(function(t){ apiStatus.textContent = t; apiStatus.style.color = t.charAt(0) === '●' ? '#ff8077' : '#9aa3b2'; }).catch(function(){}); };
    refreshStatus(); setInterval(refreshStatus, 1000);
  }
  $('demoArrive').addEventListener('change', function(){
    var sel = this.value; this.value = ''; if (!sel) return;
    if (environment.api){ environment.api.demoSelect(sel).catch(function(e){ alertLine(e.message); }); return; }
    var u = window.AUTH_USER, admin = !u || u.role === 'admin';
    var opt = this.querySelector('option[value="'+sel+'"]');
    var slot = (opt && opt.dataset.slot) || (sel === 'other' ? otherSlot(u, admin) : nextSlot(mySlots(u, admin)));
    var line = slot.charAt(0), proc = slot.slice(1);
    var last = RECORDS[0], num = Math.max.apply(null, RECORDS.map(function(r){ return +r.id.slice(2); })) + 1;
    var hm = last.time.split(':'), mins = (+hm[0])*60 + (+hm[1]) + 3;
    var st = sel === 'ok' ? 'ok' : (sel === 'hold' ? 'hold' : 'ng');
    var p = {}; DEFECTS.forEach(function(d, i){ p[d] = Math.max(2, 30 - i*3); });
    if (sel === 'ng1' || sel === 'other') p['기공'] = 90;
    if (sel === 'hold'){ p['스패터'] = 84; p['오버랩'] = 82; p['융합 불량'] = 81; }
    var r = { id:'W-'+num, date:last.date, time:pad(Math.floor(mins/60)%24)+':'+pad(mins%60), line:line+'라인', proc:proc, st:st, model:st,
              conf: st==='ok' ? 96 : Math.max.apply(null, Object.values(p)), score: st==='ok' ? 0.18 : 0.86, bead:3.4, convex:1.2, p:p, notify: st!=='ok', read:false, memo:null };
    RECORDS.unshift(r);
    var mine = inScope(r);
    if (mine) beep(st==='ok' ? 'ok' : 'alert');
    renderLog(); renderNotify(); renderBanner(); renderCard(); render();
    labelDemo();
    if (!mine) alertLine(r.id+' '+where(r)+' 도착 — 담당 외 공정이라 이 계정에는 알림 없음');
    else if (st !== 'ok') arrive(st, r);
  });
  window.__pushRecord = function(r){
    if (rec(r.id)) return;
    r.model = r.st; RECORDS.unshift(r);
    try { labelDemo(); } catch(e){}
    var fT = $('fTo'); if (fT && r.date > fT.value) fT.value = r.date;
    if (window.prototypeBumpDate) window.prototypeBumpDate(r.date);
    var mine = inScope(r);
    if (!mine){ alertLine(r.id + ' ' + where(r) + ' 도착 — 담당 외 공정이라 이 계정에는 알림 없음'); return; }
    beep(r.st === 'ok' ? 'ok' : 'alert');
    renderLog(); renderNotify(); renderBanner(); renderCard(); renderPopups();
    try { render(); } catch(e){}
    var isAdmin = window.AUTH_USER && window.AUTH_USER.role === 'admin';
    if (r.st !== 'ok' && !isAdmin) arrive(r.st, r);
    if (window.prototypeStatScope) window.prototypeStatScope();
  };
  // 새 결과 도착 팝업(FR-11 주의음과 동시, 결함·판단 보류만 · 정상은 소리만): 보던 화면은 유지, 이동은 사용자가 선택
  function arrive(st, r){
    var over = DEFECTS.filter(function(d){ return r.p[d] >= CUT; });
    $('arTitle').textContent = st==='hold' ? '판단 보류' : '결함 검출';
    $('arTime').textContent = r.time + ' 도착';
    $('arId').textContent = r.id; $('arWhere').textContent = where(r);
    $('arDefects').textContent = over.map(function(d){ return d+' '+r.p[d]+'%'; }).join(' · ') + (st==='hold' ? ' — 기준 초과 '+over.length+'건, 판단 보류' : '');
    $('arGo').dataset.id = r.id;
    $('ovArrive').className = 'ov ' + st;
    open('ovArrive');
  }
  $('arGo').addEventListener('click', function(){ close('ovArrive'); window.prototypeOpen(this.dataset.id); });
  // 로그인 후 진입: 작업자 = 담당 공정 큐 맨 앞(없으면 최신 담당 건), 관리자 = 통계
  window.AUTH_HOOKS.push(function(){
    var u = window.AUTH_USER; if (!u) return;
    $('navWorkers').style.display = u.role==='admin' ? '' : 'none';
    labelDemo();
    if (u.role === 'admin'){ if (window.prototypeHome) window.prototypeHome(); go(SCOPED()[0].id); return; }
    var q = queue(), s = SCOPED(), id = q.length ? q[0].id : (s.length ? s[0].id : START);
    if (window.prototypeOpen) window.prototypeOpen(id); else go(id);
  });
  $('navWorkers').addEventListener('click', function(){
    var seed = window.AUTH_SEED || [];
    $('wkBody').innerHTML = seed.map(function(a){
      var open = a.role==='admin' ? '-' : RECORDS.filter(function(r){ return r.model!=='ok' && !r.memo && a.scope[r.line[0]] && a.scope[r.line[0]].indexOf(r.proc)>=0; }).length + '건';
      return '<tr style="border-top:1px solid var(--divider);"><td class="mono" style="padding:8px;">'+a.no+'</td><td style="padding:8px;">'+a.name+'</td><td style="padding:8px; color:var(--muted);">'+(a.role==='admin'?'관리자':'작업자')+'</td><td style="padding:8px;">'+(a.role==='admin'?'전체':Object.keys(a.scope).map(function(l){ return l+'라인 '+a.scope[l].join('·')+'공정'; }).join(' / '))+'</td><td style="padding:8px;">'+open+'</td></tr>';
    }).join('');
    if(window.AUTH_USER?.role==='admin')window.prototypeWorkersShow();
  });
  $('zoom').addEventListener('click', function(e){ e.stopPropagation(); open('ovImage'); });
  $('jMemo').addEventListener('input', function(){ $('jCount').textContent = this.value.length + ' / 200'; });
  $('jSave').addEventListener('click', async function(e){
    e.stopPropagation();
    if ($('judgePanel').classList.contains('ro')) return;
    var r = rec(cur);
    var v = $('jVerdict').querySelector('.pickbtn[style*="rgb"], .pickbtn');
    var chosen = null;
    [].forEach.call($('jVerdict').querySelectorAll('.pickbtn'), function(b){ if (b.dataset.selected === 'true') chosen = b.textContent.trim(); });
    if (!chosen){ alertLine('판정 결과를 먼저 선택하세요'); return; }
    var q0 = queue(), wasFront = q0.length && q0[0].id === cur;
    if(!await window.Mentor.save(r,chosen,$('jMemo').value,'j'))return;
    jSnap = null;
    closeJudge();
    var q1 = queue();
    go(cur);window.Mentor.feedback('저장되었습니다');
  });
  function alertLine(msg, html){if(html){const temp=document.createElement('div');temp.innerHTML=msg;msg=temp.textContent;}window.FxToast?.show(msg);}
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape') closeTop(); });

  go(START);

  // ================= 판정 이력 (S-05 · FR-14) =================
  function note(msg){ alertLine(msg, true); }

  var sel = {};   // 체크된 작업 ID

  // 결함 종류 필터 채우기
  var d = $('fDefect');
  d.innerHTML = '<option>전체</option>' + DEFECTS.map(function(x){ return '<option value="'+x+'">'+x+'</option>'; }).join('');

  function top3(r){
    return Object.keys(r.p).map(function(k){ return [k, r.p[k]]; })
      .sort(function(a,b){ return b[1]-a[1]; }).slice(0,3);
  }
  function judgeOf(r){ return r.memo ? r.memo.judge : null; }
  function actOf(r){
    if (!r.memo) return r.model === 'ok' ? '자동 완료' : '판정 대기';
    if (r.memo.judge === '추가 검사 필요') return '추가 검사';
    return '조치 완료';
  }
  function similarCount(k){ return RECORDS.filter(function(r){ return inScope(r) && r.p[k] >= CUT && actOf(r) === '조치 완료'; }).length; }
  document.addEventListener('click', function(e){
    var t = e.target.closest('#dPast [data-similar], #dPast [data-know]'); if (!t) return; close('ovDetail');
    if (t.dataset.know){ window.openKnowledge && window.openKnowledge(t.dataset.know); return; }
    $('fFrom').value=''; $('fTo').value=''; $('fId').value='';
    ['fLine','fModel','fJudge','fAct'].forEach(function(id){ $(id).value='전체'; });
    $('fDefect').value = t.dataset.similar; $('fAct').value = '조치 완료';
    $('navHistory').click();
  });
  function actStyle(a){
    if (a === '판정 대기')     return 'color:var(--ng-text); font-weight:600;';
    if (a === '추가 검사') return 'color:var(--hold-text); font-weight:600;';
    if (a === '조치 완료')     return 'color:var(--ok-text);';
    return 'color:var(--disabled);';
  }
  function judgeChip(j, auto){
    if (!j && auto) return '<span class="pill" style="color:'+ST.ok.fg+';"><span class="dot" style="background:'+ST.ok.dot+';"></span>정상'
                          + '<span style="font-size:15px; color:var(--disabled); font-weight:400;">자동</span></span>';
    if (!j) return '<span style="font-size:15px; color:var(--disabled);">판정 전</span>';
    var s = j === '정상' ? ST.ok : (j === '결함' ? ST.ng : ST.hold);
    var label = j === '추가 검사 필요' ? '추가 검사' : j;
    return '<span class="pill" style="color:'+s.fg+';"><span class="dot" style="background:'+s.dot+';"></span>'+label+'</span>';
  }

  // ---------- 필터 ----------
  function filtered(){
    var from = $('fFrom').value, to = $('fTo').value;
    var fl = $('fLine'), opts = ['전체'];
    SCOPED().forEach(function(r){ var w = r.line+' '+r.proc+'공정'; if (opts.indexOf(w) < 0) opts.push(w); });
    opts = [opts[0]].concat(opts.slice(1).sort());
    if (fl.options.length !== opts.length || opts.some(function(o,i){ return fl.options[i].value !== o; })){
      var keep = fl.value; fl.innerHTML = opts.map(function(o){ return '<option>'+o+'</option>'; }).join(''); fl.value = opts.indexOf(keep) >= 0 ? keep : '전체';
    }
    var line = fl.value, mo = $('fModel').value, ju = $('fJudge').value;
    var df = $('fDefect').value, ac = $('fAct').value;
    var q  = $('fId').value.trim().toUpperCase();
    return RECORDS.filter(function(r){
      if (!inScope(r)) return false;
      if (from && r.date < from) return false;
      if (to   && r.date > to)   return false;
      if (line !== '전체' && r.line+' '+r.proc+'공정' !== line) return false;
      if (mo   !== '전체' && ST[r.model].name !== mo) return false;
      if (ju   !== '전체'){
        var j = judgeOf(r);
        if (j === null && r.model === 'ok') j = '정상'; // 정상 자동 건 = 확정 정상
        if (ju === '판정 전' ? j !== null : j !== ju) return false;
      }
      if (df !== '전체' && !(r.p[df] >= CUT)) return false;
      if (ac !== '전체' && actOf(r) !== ac) return false;
      if (q && r.id.toUpperCase().indexOf(q) < 0) return false;
      return true;
    });
  }

  // ---------- 렌더 ----------
  function render(){
    var list = filtered();
    var c = {ok:0, ng:0, hold:0};
    list.forEach(function(r){ c[r.model]++; });

    $('summary').innerHTML =
      '검색 결과 <strong>'+list.length+'건</strong>'
      + '<span style="color:var(--border); margin:0 9px;">|</span>'
      + '<span class="pill" style="color:'+ST.ok.fg+'; margin-right:10px;"><span class="dot" style="background:'+ST.ok.dot+';"></span>정상 '+c.ok+'</span>'
      + '<span class="pill" style="color:'+ST.ng.fg+'; margin-right:10px;"><span class="dot" style="background:'+ST.ng.dot+';"></span>결함 '+c.ng+'</span>'
      + '<span class="pill" style="color:'+ST.hold.fg+';"><span class="dot" style="background:'+ST.hold.dot+';"></span>판단 보류 '+c.hold+'</span>'
      + '<span style="color:var(--disabled); font-size:15px; margin-left:12px;">판정 대기 '
      +   list.filter(function(r){ return actOf(r)==='판정 대기'; }).length + '건</span>';

    $('rows').innerHTML = list.map(function(r){
      var m = ST[r.model], a = actOf(r);
      // 칩 폭 고정 — 칸 폭에 맞춰 균등 분배
      var chips = '<div style="display:flex; align-items:center; gap:5px;">'
      + top3(r).map(function(t){
        var over = t[1] >= CUT;
        return '<span class="chip" style="flex:1 1 82px; text-align:center; margin-right:0; '+(over ? 'color:'+m.fg+'; border-color:'+m.dot+'; background:'+m.bg+'; font-weight:600;' : 'color:var(--disabled);')+'">'
             + t[0]+' '+t[1]+'%</span>';
      }).join('')
      + '</div>';
      return '<tr class="rowhit" data-id="'+r.id+'">'
        + '<td style="text-align:center;"><input type="checkbox" class="chk" data-id="'+r.id+'"'+(sel[r.id]?' checked':'')+' style="width:13px; height:13px;"></td>'
        + '<td class="mono" style="font-weight:600;">'+r.id+'</td>'
        + '<td class="mono" style="color:var(--secondary);">'+r.date.slice(5)+' '+r.time+'</td>'
        + '<td style="color:var(--secondary);">'+where(r)+'</td>'
        + '<td>'+judgeChip(m.name === '판단 보류' ? '판단 보류' : m.name)+'</td>'
        + '<td>'+judgeChip(judgeOf(r), r.model === 'ok')+'</td>'
        + '<td>'+chips+'</td>'
        + '<td style="'+actStyle(a)+'">'+a+'</td>'
        + '<td><span class="hit" style="width:26px; height:22px; border:1px solid var(--secondary); background:#222d3b; display:inline-flex; align-items:center; justify-content:center;">'
        +   '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#dfdfdf" stroke-width="1.7"><path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z"></path><circle cx="12" cy="12" r="3"></circle></svg></span></td>'
        + '</tr>';
    }).join('');

    $('empty').style.display = list.length ? 'none' : 'block';
    $('chkAll').checked = list.length > 0 && list.every(function(r){ return sel[r.id]; });
  }


  // ---------- 이벤트 ----------
  ['fFrom','fTo','fLine','fModel','fJudge','fDefect','fAct'].forEach(function(id){
    $(id).addEventListener('change', render);
  });
  $('fId').addEventListener('input', render);
  $('search').addEventListener('click', function(){ render(); });

  function reset(){
    $('fFrom').value='2026-09-05'; $('fTo').value='2026-09-07';
    ['fLine','fModel','fJudge','fDefect','fAct'].forEach(function(id){ $(id).value='전체'; });
    $('fId').value=''; sel = {}; render();
  }
  $('reset').addEventListener('click', reset);
  $('reset2').addEventListener('click', reset);

  $('chkAll').addEventListener('change', function(){
    var on = this.checked;
    filtered().forEach(function(r){ if (on) sel[r.id]=true; else delete sel[r.id]; });
    render();
  });

  $('rows').addEventListener('click', function(e){
    var pb = e.target.closest('[data-probs]');
    if (pb){ e.stopPropagation(); go(pb.dataset.probs, true); open('ovProbs'); return; }
    var chk = e.target.closest('.chk');
    if (chk){
      if (chk.checked) sel[chk.dataset.id] = true; else delete sel[chk.dataset.id];
      render();
      return;
    }
    var tr = e.target.closest('tr[data-id]');
    if (tr){ go(tr.dataset.id); showView('result'); }
  });

  $('csv').addEventListener('click', function(){
    var n = Object.keys(sel).length || filtered().length;
    note('CSV 내보내기 &mdash; <strong>' + n + '건</strong>'
        + (Object.keys(sel).length ? ' (선택 항목)' : ' (조회 결과 전체)'));
  });



  // ---------- 화면 전환 ----------
  function navStyle(id, active){
    $(id).setAttribute('aria-current',active?'page':'false');
    $(id).style.cssText = 'padding:12px 18px; font-size:17px; cursor:pointer;'
      + (active ? ' color:var(--ink); font-weight:700; background:var(--bg); border-left:3px solid var(--ink);'
                : ' color:var(--secondary); border-left:3px solid transparent;');
  }
  window.prototypeGo=go;
  window.prototypeShow=showView;
  function showView(v){
    ['viewKnowledge','viewReports','viewOperations'].forEach(function(id){$(id)?.classList.remove('is-on');});
    ['navKnowledge','navReports'].forEach(function(id){$(id)?.setAttribute('aria-current','false');});
    document.body.classList.remove('mvp3-view-active');
    var on = v === 'history';
    $('viewResult').style.display  = on ? 'none' : 'flex';
    $('viewHistory').style.display = on ? 'flex' : 'none';
    navStyle('navResult',  !on);
    navStyle('navHistory',  on);
    closeNotify();
    if (on) render();
  }
  $('navHistory').textContent = TERM_HISTORY;
  $('termTitle').textContent  = TERM_HISTORY;
  $('summary').setAttribute('data-term', TERM_HISTORY);
  $('navResult').addEventListener('click',  function(){ showView('result'); });
  $('navHistory').addEventListener('click', function(){ showView('history'); });
  $('logAll').addEventListener('click', function(e){ e.stopPropagation(); showView('history'); });
  $('nfAll').addEventListener('click',  function(e){ e.stopPropagation(); showView('history'); });
  showView('result');

})();


;

function enhanceControls(){document.querySelectorAll('.hit:not(.ro),.rowhit,.navitem').forEach(el=>{el.tabIndex=0;el.setAttribute('role','button');if(el.hasAttribute('data-close'))el.setAttribute('aria-label','닫기');if(el.id==='zoom')el.setAttribute('aria-label','이미지 확대');});}
enhanceControls();new MutationObserver(enhanceControls).observe(document.getElementById('shell'),{childList:true,subtree:true});
document.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches('.hit,.rowhit,.navitem')){e.preventDefault();e.target.click();}});

;
(()=>{
const $=id=>document.getElementById(id);
const workspace=document.querySelector('.workspace');
let statScope='all';const SC=()=>RECORDS.filter(r=>(window.inScope?window.inScope(r):true)&&(statScope==='all'||r.line[0]===statScope));
// 모든 집계는 RECORDS(작업자 목데이터 원본) 하나에서만 계산한다.
// SC()가 이미 검사 건 단위로 한 번씩만 통과시키므로 중복 집계가 없다.
const cnt=rows=>({ok:rows.filter(r=>r.st==='ok').length,ng:rows.filter(r=>r.st==='ng').length,hold:rows.filter(r=>r.st==='hold').length,total:rows.length});
const dashboard=document.createElement('section');dashboard.id='viewDashboard';
dashboard.innerHTML=`<header class="dash-heading"><div><h1>오늘 작업 현황 <small id="statScopeName" style="font-size:20px; font-weight:500; color:#b8d8f1;"></small></h1><p id="todayDate"></p><div class="shift-picker" id="statScopePick" aria-label="통계 범위" style="margin-top:10px;"><button data-stat="all" aria-pressed="true">전체 통계</button><button data-stat="A" aria-pressed="false">A라인</button><button data-stat="B" aria-pressed="false">B라인</button></div></div><div class="shift-picker" aria-label="작업 구분"><button data-shift="all" aria-pressed="true">전체 작업</button><button data-shift="day" aria-pressed="false">주간작업</button><button data-shift="night" aria-pressed="false">야간작업</button></div></header>
<div class="today-layout"><div class="today-copy"><h2>오늘 작업 건수</h2><strong class="big-total" id="todayTotal"></strong><p>정상부터 판단 보류까지<br>오늘의 작업을 한눈에 확인하세요.</p><p id="shiftLabel"></p></div><div class="today-legend" id="todayLegend"></div><section class="briefing"><h2>오늘의 브리핑</h2><span class="brief-tag">AI 요약</span><div id="briefText"></div></section></div>
<section class="line-section" id="lineSection" style="margin:24px 0 0;"><h2>불량 발생 탐지 라인</h2><p id="lineDesc">라인별 전체 작업 대비 불량률 · 라인 아래 공정별 불량률</p><div id="lineRanking"></div></section>
<section class="trend-section"><div class="trend-head"><h2>결함 결과별 탐지건수</h2><span class="combo-legend">단위: 건 · 그래프별 세로축 범위 상이</span></div>
<form id="periodForm" class="period-form"><label>조회 기간<select id="dashPeriod"><option value="today">오늘</option><option value="all" selected>전체 기간</option><option value="7">최근 7일</option><option value="30">최근 30일</option><option value="week">이번 주</option><option value="month">이번 달</option><option value="custom">직접 선택</option></select></label><label>시작일<input type="date" id="dashFrom" required></label><label>종료일<input type="date" id="dashTo" required></label><button type="submit">조회</button></form>
<p class="filter-error" id="dashError" role="alert"></p><div class="trend-head"><div><span id="rangeLabel"></span><strong class="trend-value" id="rangeTotal"></strong></div><span id="seriesLabel"></span></div><div id="trendChart" class="trend-chart"></div><p class="chart-note">불량률 = 결함 작업 건수 ÷ 전체 작업 건수 × 100 · 판단 보류는 분모에 포함하며 불량 건수에는 포함하지 않습니다.</p></section>
<div class="dashboard-bottom"><section><h2>주요 결함 유형</h2><p>선택 기간의 기준 초과 빈도 · 복수 결함 중복 집계</p><form id="defectPeriodForm" class="period-form"><label>조회 기간<select id="defectPeriod"><option value="all">전체 기간</option><option value="7">최근 7일</option><option value="30">최근 30일</option><option value="month">이번 달</option><option value="custom">직접 선택</option></select></label><label>시작일<input id="defectFrom" type="date" required></label><label>종료일<input id="defectTo" type="date" required></label><button type="submit">조회</button></form><p id="defectError" role="alert"></p><p id="defectRange"></p><div id="defectWrap" style="position:relative; max-width:calc(100vw / var(--pz, 1) - 96px);"><div id="defectRanking"></div></div></section></div>`;
workspace.prepend(dashboard);workspace.append($('ovWorkers'));
const dashBody=document.createElement('div');dashBody.className='dash-body';
const rail=document.createElement('aside');rail.className='summary-rail';rail.setAttribute('aria-label','작업 요약');rail.id='summaryRail';
const mainContent=document.createElement('div');mainContent.className='dash-main';
Array.from(dashboard.children).slice(1).forEach(el=>mainContent.appendChild(el));dashBody.append(rail,mainContent);dashboard.append(dashBody);

const nav=document.getElementById('navDashboard');nav.classList.add('navitem');nav.setAttribute('role','button');nav.tabIndex=0;
const backRow=document.createElement('div');backRow.className='back-row';backRow.innerHTML='<button class="back-button" id="viewBack" aria-label="이전 화면으로 돌아가기"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m12 5-7 7 7 7M5 12h15"/></svg>돌아가기</button>';workspace.prepend(backRow);
let view='dashboard',stack=[];
const snapshot=()=>({view,id:$('hId').textContent,scroll:window.scrollY});
function show(next,id,remember=true){['viewKnowledge','viewReports','viewOperations'].forEach(id=>$(id)?.classList.remove('is-on'));document.body.classList.remove('mvp3-view-active');document.querySelectorAll('.topnav .navitem').forEach(el=>el.setAttribute('aria-current','false'));if(remember)stack.push(snapshot());window.prototypeShow(next==='history'?'history':'result');if(id)window.prototypeGo(id);view=next;$('ovWorkers').style.display=next==='workers'?'block':'none';dashboard.style.display=next==='dashboard'?'block':'none';if(next==='dashboard'||next==='workers'){$('viewResult').style.display='none';$('viewHistory').style.display='none';}for(const [navId,target] of [['navDashboard','dashboard'],['navResult','result'],['navHistory','history'],['navWorkers','workers']])$(navId).setAttribute('aria-current',target===next?'page':'false');$('viewBack').disabled=stack.length===0;window.scrollTo(0,0);}
window.prototypeWorkersShow=()=>{if(window.AUTH_USER?.role==='admin')show('workers');};
$('viewBack').onclick=()=>{const prev=stack.pop();if(prev){show(prev.view,prev.id,false);window.scrollTo(0,prev.scroll);}};
// Capture existing navigation before its listeners run, preserving the prior screen and selected sample.
document.addEventListener('click',e=>{const t=e.target.closest('#navDashboard,#navResult,#navHistory,#logAll,#nfAll,#log [data-go],#log [data-go] *,#viewHistory tbody tr');if(!t)return;if(e.target.matches('input[type=checkbox]'))return;
if(t.matches('#viewHistory tbody tr')&&e.target.closest('[data-prob]'))return;
e.stopImmediatePropagation();const row=t.closest('[data-go]');const hist=t.closest('tr[data-id]');if(row)show('result',row.dataset.go);else if(hist)show('result',hist.dataset.id);else show(t.id==='navDashboard'?'dashboard':t.id==='navResult'?'result':'history');},true);
const colors={ok:'#65d69a',ng:'#ff8077',hold:'#efb858',total:'#c5c0ff'};const names={ok:'정상',ng:'결함',hold:'판단 보류',total:'전체 판정'};const bgs={ok:'#1d3026',ng:'#352522',hold:'#332c1f'};
const today=new Date();today.setHours(12,0,0,0);const iso=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;const shiftDate=(d,n)=>{const copy=new Date(d);copy.setDate(copy.getDate()+n);return copy;};
// 시연 기준일 = 목 데이터의 마지막 날짜. 관리자·작업자가 같은 기준을 쓴다.
const allDates=RECORDS.map(r=>r.date).sort(),spanFrom=allDates[0];let demoDate=allDates[allDates.length-1];
let demoDay=new Date(demoDate+'T12:00:00');
const shiftOK=r=>{if(shift==='all')return true;const h=+String(r.time||'12:00').slice(0,2),isDay=h>=6&&h<18;return shift==='day'?isDay:!isDay;};
const dayList=(a,b)=>{const out=[];let d=new Date(a+'T12:00:00');const z=new Date(b+'T12:00:00');while(d<=z&&out.length<400){out.push(iso(d));d=shiftDate(d,1);}return out;};
let shift='all',from=spanFrom,to=demoDate;
window.prototypeBumpDate=function(d){if(!d||d<=demoDate)return;demoDate=d;demoDay=new Date(d+'T12:00:00');to=demoDate;if($('dashTo'))$('dashTo').value=to;if($('defectPeriod')&&$('defectPeriod').value!=='custom')defectPreset();if(window.prototypeStatScope)window.prototypeStatScope();};
window.statusPie=function(c,admin=false){const cx=235,cy=admin?160:142,R=admin?104:84,EX=12,fills={ok:'#39465b',ng:'#ff8077',hold:'#e2ab5a'},strong={ok:'#e5e7eb',ng:'#ff8077',hold:'#e2ab5a'},weak={ok:'#9aa4b2',ng:'#ff8077',hold:'#e2ab5a'},lead={ok:'#5a6b85',ng:'#ff8077',hold:'#e2ab5a'},nm={ok:'정상',ng:'결함',hold:'판단 보류'};
  const footY=admin?306:262,textY=admin?329:285,viewHeight=admin?340:296;
  const foot='<path d="M16 '+footY+' H544" stroke="#3a4759" stroke-opacity=".7"/><text x="16" y="'+textY+'" fill="#9aa4b2" font-size="13">전체 작업</text><text x="544" y="'+textY+'" text-anchor="end" fill="#e5e7eb" font-size="15" font-weight="600">'+c.total+'건</text>';
  if(!c.total)return '<svg class="admin-pie" viewBox="0 0 560 '+viewHeight+'" role="img" aria-label="선택 기간에 데이터가 없습니다"><desc>판정 현황 원그래프. 표시할 작업이 없습니다.</desc><circle cx="'+cx+'" cy="'+cy+'" r="'+R+'" fill="none" stroke="#2b3746" stroke-width="2"/><text x="'+cx+'" y="'+(cy+5)+'" text-anchor="middle" fill="#9aa4b2" font-size="15">데이터 없음</text>'+foot+'</svg>';
  const pt=(a,r,ox,oy)=>[(cx+ox+r*Math.sin(a)).toFixed(1),(cy+oy-r*Math.cos(a)).toFixed(1)];
  let acc=0;const slices=['ng','hold','ok'].map(k=>{const fr=c[k]/c.total,s={k:k,fr:fr,a0:acc*2*Math.PI,a1:(acc+fr)*2*Math.PI};acc+=fr;s.mid=(s.a0+s.a1)/2;return s;}).filter(s=>s.fr>0);
  const wedges=slices.map(s=>{const ox=s.k==='ng'?EX*Math.sin(s.mid):0,oy=s.k==='ng'?-EX*Math.cos(s.mid):0,attrs=`class="pie-sector" tabindex="0" role="img" aria-label="${nm[s.k]} ${c[s.k]}건 · ${(s.fr*100).toFixed(1)}%" style="transform-origin:${(cx+ox).toFixed(1)}px ${(cy+oy).toFixed(1)}px"`,t=`<title>${nm[s.k]} ${c[s.k]}건 · ${(s.fr*100).toFixed(1)}%</title>`;
   if(s.fr>=1)return `<circle ${attrs} cx="${(cx+ox).toFixed(1)}" cy="${(cy+oy).toFixed(1)}" r="${R}" fill="${fills[s.k]}">${t}</circle>`;
   const p0=pt(s.a0,R,ox,oy),p1=pt(s.a1,R,ox,oy);return `<path ${attrs} d="M${(cx+ox).toFixed(1)} ${(cy+oy).toFixed(1)} L${p0[0]} ${p0[1]} A${R} ${R} 0 ${s.fr>.5?1:0} 1 ${p1[0]} ${p1[1]} Z" fill="${fills[s.k]}">${t}</path>`;}).join('');
  const marks=slices.map(s=>{const ox=s.k==='ng'?EX*Math.sin(s.mid):0,oy=s.k==='ng'?-EX*Math.cos(s.mid):0,a=pt(s.mid,R-6,ox,oy),e=pt(s.mid,R+24,ox,oy);return {k:s.k,fr:s.fr,side:Math.sin(s.mid)>=0?1:-1,ax:+a[0],ay:+a[1],ex:+e[0],ey:Math.min(admin?286:242,Math.max(28,+e[1]))};});
  [1,-1].forEach(side=>{const g=marks.filter(m=>m.side===side).sort((a,b)=>a.ey-b.ey);for(let i=1;i<g.length;i++)if(g[i].ey-g[i-1].ey<44)g[i].ey=g[i-1].ey+44;});
  const tags=marks.map(m=>{const hx=m.side>0?Math.min(444,m.ex+34):Math.max(116,m.ex-34),tx=hx+m.side*8,anchor=m.side>0?'start':'end';
   return `<path d="M${m.ax} ${m.ay} L${m.ex} ${m.ey.toFixed(1)} H${hx.toFixed(1)}" fill="none" stroke="${lead[m.k]}" stroke-width="1.4"/><text x="${tx.toFixed(1)}" y="${(m.ey-4).toFixed(1)}" text-anchor="${anchor}" fill="${strong[m.k]}" font-size="14.5" font-weight="700">${nm[m.k]} ${c[m.k]}건</text><text x="${tx.toFixed(1)}" y="${(m.ey+14).toFixed(1)}" text-anchor="${anchor}" fill="${weak[m.k]}" font-size="12.5">${(m.fr*100).toFixed(1)}%</text>`;}).join('');
  return `<svg class="admin-pie" viewBox="0 0 560 ${viewHeight}" role="img" aria-label="전체 ${c.total}건: 정상 ${c.ok}건, 결함 ${c.ng}건, 판단 보류 ${c.hold}건"><desc>판정 현황 원그래프. 결함 조각을 살짝 띄워 강조했습니다.</desc>${wedges}${tags}${foot}</svg>`;}

function drawToday(){
 const dashU=window.AUTH_USER,dashAdmin=!(dashU&&dashU.role!=='admin');
 const d=cnt(SC().filter(r=>r.date===demoDate&&shiftOK(r)));
 const waiting=SC().filter(r=>!r.memo&&r.st!=='ok').length,recorded=SC().filter(r=>r.memo).length,extra=SC().filter(r=>r.memo&&r.memo.judge==='추가 검사 필요').length;
 $('summaryRail').innerHTML=[['오늘 작업',d.total,'건','','ok'],['오늘 불량률',d.total?(d.ng/d.total*100).toFixed(1):'0.0','%','결함 '+d.ng+'건 / 전체 '+d.total+'건','ng'],['확인 필요',waiting,'건','판정 미완료','hold'],['조치 기록',recorded,'건','기록 보유','purple'],['생성된 보고서',3,'건','','blue']].map(([label,value,unit,note,tone])=>'<section class="summary-item tone-'+tone+'"><h2>'+label+'</h2><strong>'+value+'<small>'+unit+'</small></strong><p>'+note+'</p></section>').join('');
$('todayDate').textContent=demoDay.toLocaleDateString('ko-KR',{year:'numeric',month:'long',day:'numeric',weekday:'long'});$('todayTotal').innerHTML=d.total+'<small>건</small>';$('shiftLabel').textContent={all:'전체 작업 기준',day:'주간작업 기준',night:'야간작업 기준'}[shift];

 $('todayLegend').innerHTML=window.statusPie(d);
 const prevDays=Math.max(1,dayList(spanFrom,demoDate).length-1);
 const avg=SC().filter(r=>r.date<demoDate&&r.st==='ng').length/prevDays,diff=d.ng-avg;
 const defectCounts={};SC().forEach(r=>Object.entries(r.p).forEach(([k,v])=>{if(v>=CUT)defectCounts[k]=(defectCounts[k]||0)+1;}));
 const topDefect=Object.entries(defectCounts).sort((a,b)=>b[1]-a[1])[0];
 $('lineDesc').textContent=dashAdmin?'라인별 전체 작업 대비 불량률 · 라인 아래 공정별 불량률':'내 담당 공정 · 공정별 전체 작업 대비 불량률';
 const lines={};SC().filter(r=>r.st==='ng').forEach(r=>lines[r.line]=(lines[r.line]||0)+1);
 const ranked=Object.entries(lines).sort((a,b)=>b[1]-a[1]);
 $('briefText').innerHTML='<p>오늘 결함은 <strong>'+d.ng+'건</strong> 탐지되었습니다. 이전 기간 일평균 '+avg.toFixed(1)+'건 대비 <strong>'+Math.abs(diff).toFixed(1)+'건 '+(diff>=0?'더 많이':'더 적게')+'</strong> 발생했습니다.</p><p>가장 많이 탐지된 유형은 <strong>'+(topDefect?topDefect[0]:'없음')+'</strong>입니다. '+(ranked.length?'<strong>'+ranked[0][0]+'</strong>의 결함 작업을 우선 확인하고 설비·용접 조건을 점검해 주세요.':'현재 점검 권고 대상이 없습니다.')+'</p><p class="brief-foot">원인은 추가 확인 필요<br>비교 기준: 기준일 이전 일평균 [확인 필요]</p>';
 const lineTotals={};SC().forEach(r=>lineTotals[r.line]=(lineTotals[r.line]||0)+1);
 if(!dashAdmin){const rows=[];Object.keys(dashU.scope).forEach(l=>dashU.scope[l].forEach(p=>{const all=SC().filter(r=>r.line===l+'라인'&&r.proc===p),ng=all.filter(r=>r.st==='ng').length,rate=all.length?(ng/all.length*100).toFixed(1):'0.0';rows.push('<div class="line-row"><div><strong>'+l+'라인 '+p+'공정</strong><span>불량 '+ng+'건 / 전체 '+all.length+'건 · 불량률 '+rate+'%</span></div><div class="line-track"><i style="width:'+rate+'%"></i></div></div>');}));$('lineRanking').innerHTML=rows.join('');}
 else $('lineRanking').innerHTML=ranked.length?ranked.map(([name,count],i)=>{const rate=(count/lineTotals[name]*100).toFixed(1);const procs=['1','2','3'].map(p=>{const all=SC().filter(r=>r.line===name&&r.proc===p),ng=all.filter(r=>r.st==='ng').length;return '<div class="line-row proc"><div><strong>'+p+'공정</strong><span>불량 '+ng+'건 / 전체 '+all.length+'건 · 불량률 '+(all.length?(ng/all.length*100).toFixed(1):'0.0')+'%</span></div><div class="line-track"><i style="width:'+(all.length?ng/all.length*100:0)+'%"></i></div></div>';}).join('');
  return '<div class="line-row hit ro"><div><strong>'+(i+1)+'. '+name+'</strong><span>불량 '+count+'건 / 전체 '+lineTotals[name]+'건 · 불량률 '+(count/lineTotals[name]*100).toFixed(1)+'%</span></div><div class="line-track"><i style="width:'+count/lineTotals[name]*100+'%"></i></div></div><div class="line-procs">'+procs+'</div>';}).join(''):'<p>결함이 탐지된 라인이 없습니다.</p>';
}

function drawTrend(){
 const base=SC().filter(r=>shiftOK(r)&&r.date>=from&&r.date<=to);
 const rows=base.length?dayList(from,to).map(date=>{const v=cnt(base.filter(r=>r.date===date));return {date,...v,rate:v.total?v.ng/v.total*100:0};}):[];
 const total=rows.reduce((sum,r)=>sum+r.total,0),ng=rows.reduce((sum,r)=>sum+r.ng,0);
 $('rangeLabel').textContent=from+' — '+to+' · '+{all:'전체 작업',day:'주간작업',night:'야간작업'}[shift];
 $('rangeTotal').innerHTML=total.toLocaleString('ko-KR')+'<small>건</small>';
 $('seriesLabel').innerHTML=rows.length?'<span>기간 전체 불량률</span><strong class="period-rate">'+(total?ng/total*100:0).toFixed(1)+'%</strong><small>결함 '+ng+'건 / 전체 '+total+'건</small>':'기간 전체 불량률 —';
 if(!rows.length){$('trendChart').innerHTML='<div class="empty-dashboard">선택한 기간에 데이터가 없습니다.<br>'+spanFrom+' — '+demoDate+' 사이로 기간을 선택해 주세요.</div>';return;}

 const max=Math.max(5,Math.ceil(Math.max(...rows.flatMap(r=>[r.ng,r.hold,r.ok]))/10)*10),x=i=>60+(i+.5)*940/rows.length;
 $('trendChart').innerHTML='<div id="dateReadout" aria-live="polite">날짜별 탐지 건수</div>'+['ng','hold','ok'].map(k=>{
 const max=Math.max(2,Math.ceil(Math.max(...rows.map(r=>r[k]))/2)*2);const total=rows.reduce((n,r)=>n+r[k],0),pts=rows.map((r,i)=>[x(i),130-r[k]/max*100]);
 return '<section class="result-series"><div class="series-title" style="color:'+colors[k]+'"><strong>'+names[k]+'</strong><span>기간 합계 <b>'+total+'건</b></span></div><svg viewBox="0 0 1040 166" role="group" aria-label="'+names[k]+' 일별 탐지 건수">'+[0,max/2,max].map(n=>'<text x="44" y="'+(135-n/max*100)+'" text-anchor="end" fill="#b8c5d6" font-size="13">'+n+'</text><path d="M60 '+(130-n/max*100)+' H1000" stroke="#354455" stroke-dasharray="3 7"/>').join('')+'<defs><linearGradient id="area-'+k+'" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="'+colors[k]+'" stop-opacity="0.3"/><stop offset="100%" stop-color="'+colors[k]+'" stop-opacity="0"/></linearGradient></defs><path class="series-area" d="M '+pts[0][0]+' 130 L '+pts.map(p=>p.join(' ')).join(' L ')+' L '+pts[pts.length-1][0]+' 130 Z" fill="url(#area-'+k+')"/><polyline points="'+pts.map(p=>p.join(',')).join(' ')+'" fill="none" stroke="'+colors[k]+'" stroke-width="2"/>'+pts.map((p,i)=>'<rect class="date-zone" tabindex="0" data-index="'+i+'" data-x="'+p[0]+'" data-y="'+p[1]+'" x="'+(60+i*940/rows.length)+'" y="15" width="'+940/rows.length+'" height="120" fill="transparent" aria-label="'+rows[i].date+' '+names[k]+' '+rows[i][k]+'건"><title>'+rows[i].date+' '+rows[i][k]+'건</title></rect>').join('')+rows.map((r,i)=>rows.length<=7||i===0||i===rows.length-1||i===Math.floor(rows.length/2)?'<text x="'+x(i)+'" y="159" text-anchor="middle" fill="#b8c5d6" font-size="13">'+r.date.slice(5)+'</text>':'').join('')+'<line class="trend-guide" y1="15" y2="130" stroke="'+colors[k]+'" stroke-dasharray="2 3" visibility="hidden" pointer-events="none"/><circle class="trend-dot" r="4" fill="'+colors[k]+'" stroke="var(--surface-soft)" stroke-width="2" visibility="hidden" pointer-events="none"/></svg><div class="trend-tooltip" role="status" hidden></div></section>';

 }).join('');
 const select=i=>{const r=rows[i];$('dateReadout').textContent=r.date+' · 결함 '+r.ng+'건 · 판단 보류 '+r.hold+'건 · 정상 '+r.ok+'건';};
 document.querySelectorAll('#trendChart .date-zone').forEach(el=>{
  const section=el.closest('.result-series'),svg=el.closest('svg'),guide=svg.querySelector('.trend-guide'),dot=svg.querySelector('.trend-dot'),tip=section.querySelector('.trend-tooltip');
  const show=()=>{select(+el.dataset.index);guide.setAttribute('x1',el.dataset.x);guide.setAttribute('x2',el.dataset.x);dot.setAttribute('cx',el.dataset.x);dot.setAttribute('cy',el.dataset.y);guide.setAttribute('visibility','visible');dot.setAttribute('visibility','visible');tip.textContent=el.getAttribute('aria-label');tip.hidden=false;};
  const hide=()=>{if(section.contains(document.activeElement))return;guide.setAttribute('visibility','hidden');dot.setAttribute('visibility','hidden');tip.hidden=true;};
  el.onmouseenter=el.onfocus=show;el.onmouseleave=el.onblur=hide;
 });
}

function preset(){let start=demoDay;switch($('dashPeriod').value){case'all':$('dashFrom').value=spanFrom;$('dashTo').value=demoDate;return;case'7':start=shiftDate(demoDay,-6);break;case'30':start=shiftDate(demoDay,-29);break;case'week':start=shiftDate(demoDay,-((demoDay.getDay()+6)%7));break;case'month':start=new Date(demoDay.getFullYear(),demoDay.getMonth(),1,12);break;case'custom':return;}$('dashFrom').value=iso(start);$('dashTo').value=iso(demoDay);}
$('dashFrom').value=from;$('dashTo').value=to;$('dashPeriod').onchange=preset;for(const id of ['dashFrom','dashTo'])$(id).onchange=()=>{$('dashPeriod').value='custom';};$('periodForm').onsubmit=e=>{e.preventDefault();if($('dashFrom').value>$('dashTo').value){$('dashError').textContent='시작일이 종료일보다 늦습니다. 기간을 다시 선택해 주세요.';return;}$('dashError').textContent='';from=$('dashFrom').value;to=$('dashTo').value;drawTrend();};
function applyStatScope(){const u=window.AUTH_USER,admin=!u||u.role==='admin';$('statScopePick').style.display=admin?'':'none';if(!admin)statScope='all';$('statScopeName').textContent=admin?(statScope==='all'?'· 전체 통계':'· '+statScope+'라인'):'· 내 담당 '+Object.keys(u.scope).map(l=>l+'라인 '+u.scope[l].join('·')+'공정').join(' / ');document.querySelectorAll('[data-stat]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.stat===statScope));}
dashboard.addEventListener('click',e=>{const st=e.target.closest('[data-stat]');if(st){statScope=st.dataset.stat;applyStatScope();drawToday();drawTrend();drawDefects();return;}const s=e.target.closest('[data-shift]');if(s){shift=s.dataset.shift;document.querySelectorAll('[data-shift]').forEach(b=>b.setAttribute('aria-pressed',b===s));drawToday();drawTrend();}});

const sampleDates=RECORDS.map(r=>r.date).sort();
function defectPreset(){let start=demoDay,end=demoDay;switch($('defectPeriod').value){case'all':$('defectFrom').value=spanFrom;$('defectTo').value=demoDate;return;case'7':start=shiftDate(demoDay,-6);break;case'30':start=shiftDate(demoDay,-29);break;case'month':start=new Date(demoDay.getFullYear(),demoDay.getMonth(),1,12);break;case'custom':return;}$('defectFrom').value=iso(start);$('defectTo').value=iso(end);}
function drawDefects(){const begin=$('defectFrom').value,end=$('defectTo').value;if(begin>end){$('defectError').textContent='시작일이 종료일보다 늦습니다.';return;}$('defectError').textContent='';
const rows=SC().filter(r=>r.date>=begin&&r.date<=end),counts={};
const KEYS=(typeof DEFECTS!=='undefined')?DEFECTS.slice():[];KEYS.forEach(d=>counts[d]=0);
rows.forEach(r=>Object.entries(r.p).forEach(([k,v])=>{if(v>=CUT){if(counts[k]===undefined){counts[k]=0;KEYS.push(k);}counts[k]++;}}));
$('defectRange').textContent=begin+' — '+end+' · 작업 '+rows.length+'건';
$('defectWrap').style.width='100%';
if(!rows.length||!KEYS.length){$('defectRanking').innerHTML='<div class="empty-dashboard">해당 기간에 데이터가 없습니다.</div>';return;}
const ranked=KEYS.map(d=>[d,counts[d]]).sort((a,b)=>b[1]-a[1]);
const max=Math.max(1,...ranked.map(r=>r[1])),W=1000,step=(W-72)/ranked.length;
$('defectRanking').innerHTML='<svg viewBox="0 0 '+W+' 300" role="img" aria-label="선택 기간 결함 유형별 기준 초과 건수">'
+[0,.5,1].map(n=>'<text x="46" y="'+(225-n*180)+'" text-anchor="end" fill="#b8c3d1" font-size="13">'+(max*n).toFixed(1)+'</text><path d="M56 '+(220-n*180)+' H'+(W-12)+'" stroke="#394657" stroke-dasharray="3 6"/>').join('')
+ranked.map(([name,n],i)=>{const x=(56+(i+.5)*step).toFixed(1),h=n/max*180,y=(220-h).toFixed(1),parts=String(name).split(' ').flatMap(w=>w.match(/.{1,4}/g)||[]);
 return '<g class="defect-lollipop" tabindex="0" role="img" aria-label="'+name+' '+n+'건 강조" style="transform-origin:'+x+'px '+y+'px" opacity="'+(n?1:.34)+'"><path d="M'+x+' 220 V'+y+'" stroke="#39465b" stroke-width="3" stroke-linecap="round"/>'+'<circle cx="'+x+'" cy="'+y+'" r="7" fill="#ff8077"/><title>'+name+' '+n+'건</title></g>'
 +'<text x="'+x+'" y="'+(220-h-17).toFixed(1)+'" text-anchor="middle" fill="'+(n?'#fff':'#7d8797')+'" font-size="16" font-weight="600">'+n+'</text>'
 +'<text text-anchor="middle" fill="#e5e7eb" font-size="14">'+parts.map((part,j)=>'<tspan x="'+x+'" y="'+(247+j*19)+'">'+part+'</tspan>').join('')+'</text>';}).join('')
+'</svg>';}
$('defectPeriod').onchange=defectPreset;['defectFrom','defectTo'].forEach(id=>$(id).onchange=()=>{$('defectPeriod').value='custom';});$('defectPeriodForm').onsubmit=e=>{e.preventDefault();drawDefects();};defectPreset();drawDefects();


new MutationObserver(drawToday).observe($('card'),{childList:true});drawToday();drawTrend();show('dashboard',null,false);
/* S-09: 로그인 직후 S-01 대시보드 직행용 (뒤로가기 스택도 초기화) */
window.prototypeStatScope=()=>{statScope='all';applyStatScope();drawToday();drawTrend();drawDefects();};
window.prototypeHome=()=>{stack.length=0;show('dashboard',null,false);};
window.prototypeAdminOpen=id=>show('result',id);
window.prototypeOpen=id=>{stack.length=0;show('result',id,false);};
})();



;
(()=>{const $=id=>document.getElementById(id); AUTH_SEED=environment.accounts.map(u=>({...u})); window.AUTH_SEED=AUTH_SEED; window.AUTH_USER=null;
      const user=environment.account; const label=$('userName');label.replaceChildren();
      for(const value of [user.name,user.no,user.role==='admin'?'관리자 · 전체':Object.entries(user.scope).map(([line,ps])=>line+'라인 '+ps.join('·')+'공정').join(' / ')]){const span=document.createElement('span');span.textContent=value;label.append(span)}
      label.children[0].style.color='var(--ink)';label.children[1].className='mono';label.children[2].style.cssText='border:1px solid var(--border);padding:2px 8px;font-size:15px';
      $('auth').classList.add('hidden');
      $('logoutBtn').addEventListener('click',async e=>{e.preventDefault();e.stopImmediatePropagation();const b=e.currentTarget;b.disabled=true;try{await environment.logout()}catch(error){b.disabled=false;window.FxToast?.show(error.message||'로그아웃하지 못했습니다.')}},true);
    })();
;

(()=>{
 const $=id=>document.getElementById(id),isAdmin=()=>window.AUTH_USER?.role==='admin';
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const labels={ok:'정상',ng:'결함',hold:'판단 보류'},colors={ok:'var(--ok)',ng:'var(--ng)',hold:'var(--hold)'};
 // The sample date is explicit: production dates and simulated dates must not be mixed.
 const demoDate=RECORDS.map(r=>r.date).sort().at(-1);
 const exampleCall=RECORDS.find(r=>r.id==='W-1047');
 if(exampleCall&&!exampleCall.callAdmin)exampleCall.callAdmin={by:'20240001 김길동',at:exampleCall.date+' 14:20',demo:true};
 const pending=r=>!!r?.callAdmin&&!r.callAdmin.completed;
 let completedCalls={};try{completedCalls=JSON.parse(sessionStorage.getItem('wd82_completed_calls')||'{}');}catch(e){}
 RECORDS.forEach(r=>{if(r.callAdmin&&completedCalls[r.id+'|'+r.callAdmin.at])r.callAdmin.completed=completedCalls[r.id+'|'+r.callAdmin.at];});
 const scopeText=u=>Object.entries(u.scope||{}).map(([line,ps])=>line+'라인 '+ps.join('·')+'공정').join(' / ');
 const dateOffset=(date,days)=>{const d=new Date(date+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+days);return d.toISOString().slice(0,10);};
 const summaryStart=dateOffset(demoDate,-29),summaryEnd=demoDate,previousStart=dateOffset(summaryStart,-30),previousEnd=dateOffset(summaryStart,-1);
 const dates=Array.from({length:30},(_,i)=>dateOffset(summaryStart,i));
 let line='all',proc='all',worker='all',start=demoDate,end=demoDate;
 const selectedWorker=()=>window.AUTH_SEED.find(u=>u.no===worker);
 const workerAllows=(l,p)=>worker==='all'||!!selectedWorker()?.scope[l]?.includes(p);
 const inFilter=r=>(line==='all'||r.line===line+'라인')&&(proc==='all'||r.proc===proc)&&workerAllows(r.line[0],r.proc);
 const pane=document.createElement('div');pane.id='adminPane';$('viewDashboard').append(pane);
 pane.innerHTML=`<header class="dash-heading"><div><h1>작업 현황</h1><p>관리자 · <span id="adminScope">전체 라인 · 전체 공정</span></p></div><p>시연 기준일 ${demoDate}</p></header>
 <div class="dash-body"><aside class="summary-rail" id="adminSummary" aria-label="전체 라인 지난 30일 작업 요약"></aside><div class="dash-main">
 <form class="period-form admin-filter" id="adminFilter"><label>라인<select id="adminLine"><option value="all">전체 라인</option><option value="A">A라인</option><option value="B">B라인</option></select></label><label>공정<select id="adminProc"><option value="all">전체 공정</option><option value="1">1공정</option><option value="2">2공정</option><option value="3">3공정</option></select></label><label>조회 기간<select id="adminPeriod"><option value="today">오늘</option><option value="7">최근 7일</option><option value="30">최근 30일</option><option value="custom">직접 선택</option></select></label><label>시작일<input id="adminFrom" type="date" value="${demoDate}" required></label><label>종료일<input id="adminTo" type="date" value="${demoDate}" required></label><button type="submit">조회</button><span id="adminError" role="alert"></span></form>
 <div class="admin-top"><section class="admin-section"><h2>판정 현황</h2><p id="adminRange"></p><div class="admin-status-body"><div class="shift-picker admin-status-pick" aria-label="판정 현황 라인 선택"><button type="button" data-admin-line="all" aria-pressed="true">전체 통계</button><button type="button" data-admin-line="A" aria-pressed="false">A라인</button><button type="button" data-admin-line="B" aria-pressed="false">B라인</button></div><div id="adminStatus" class="admin-donut-layout"></div></div><p>불량률 = 결함 건수 ÷ 전체 작업 건수 × 100 · 판단 보류는 전체 작업 건수에 포함합니다.</p></section>
 <section class="admin-section admin-daily-brief"><h2>오늘의 브리핑</h2><p>오늘 전체 기준 · 조회 조건과 무관</p><div id="adminDailyBrief"></div><p class="admin-sub">시연 기준일 ${demoDate} · 전체 라인·공정<br>비교: 이전 30일 · 기록 없는 날은 0건<br>원인은 추가 확인 필요</p></section></div>
 <div class="admin-split"><section class="admin-section"><h2>주요 결함 유형</h2><p>선택 기간 · 기준 초과 빈도 · 복수 결함 중복 집계</p><p id="adminDefectRange"></p><div id="adminDefects"></div></section>
 <section class="admin-section"><div class="admin-section-head"><h2>관리자 호출 <span class="admin-badge" id="adminCallCount"></span></h2><span class="admin-sub">작업자의 요청</span></div><p>선택한 작업자·라인·공정의 호출 이력입니다. 조회 기간과 관계없이 표시합니다.</p><div class="admin-list" id="adminCalls"></div></section></div>
 <section class="admin-section"><div class="quality-heading"><div><h2>라인·공정별 품질 현황</h2><p>선택 기간 · 정상·판단 보류·결함 비율 · 막대 위 숫자는 정상률입니다.</p></div><div class="admin-quality-legend"><span style="color:#e5e7eb">정상</span><span style="color:var(--hold)">판단 보류</span><span style="color:var(--ng)">결함</span></div></div><p class="quality-readout" id="qualityReadout">정상률 · 막대에 마우스를 올리면 상세 건수를 확인할 수 있습니다.</p><div id="adminLines"></div><div class="chart-tooltip" id="qualityTooltip" role="status" hidden></div></section>
 </div></div>`;
 const count=rows=>({ok:rows.filter(r=>r.st==='ok').length,ng:rows.filter(r=>r.st==='ng').length,hold:rows.filter(r=>r.st==='hold').length,total:rows.length});
 const rate=c=>c.total?(100*c.ng/c.total).toFixed(1)+'%':'—';
 const row=(r,call=false)=>`<button type="button" class="admin-work" data-admin-go="${esc(r.id)}"><strong class="mono">${esc(r.id)}</strong><span>${esc(r.line)} ${esc(r.proc)}공정</span><span style="color:${colors[r.st]}">${labels[r.st]}</span><span class="admin-sub">${call?esc(r.callAdmin.by)+' · '+esc(r.callAdmin.at):esc(r.date+' '+r.time)+' · '+(r.confirmed?'확인됨 · 조치 대기':'새 TASK')}</span><span class="admin-arrow">분석 결과</span></button>`;
 const callRow=r=>'<div>'+row(r,true)+(r.callAdmin.completed?'<p class="admin-sub">완료 · '+esc(r.callAdmin.completed.by)+' · '+esc(r.callAdmin.completed.at)+'</p>':'<button type="button" class="admin-inline" data-complete-call="'+esc(r.id)+'">완료</button>')+'</div>';
 let acknowledgedCalls={};try{acknowledgedCalls=JSON.parse(sessionStorage.getItem('wd82_ack_calls')||'{}');}catch(e){}
 const callKey=r=>r.id+'|'+r.callAdmin.at;
 window.renderAdminCallNotifications=()=>{
  if(!isAdmin())return;const calls=RECORDS.filter(r=>r.callAdmin).sort((a,b)=>b.callAdmin.at.localeCompare(a.callAdmin.at)),open=calls.filter(pending),fresh=open.filter(r=>!r.callAdmin.acknowledged);
  $('badge').textContent=fresh.length;$('badge').style.display=fresh.length?'flex':'none';$('nfCount').textContent='미처리 '+open.length+' · 새 알림 '+fresh.length;
  const groups=[['요청됨',fresh],['확인됨',open.filter(r=>r.callAdmin.acknowledged)],['호출 완료',calls.filter(r=>r.callAdmin.completed)]];
  $('nfBody').innerHTML=groups.filter(([,items])=>items.length).map(([title,items])=>'<div class="call-notify-heading">'+title+' '+items.length+'건</div>'+items.map(r=>'<div class="call-notify-row '+(title==='요청됨'?'is-new':'')+'"><button type="button" class="call-notify-link" data-admin-go="'+esc(r.id)+'"><span class="call-notify-dot"></span><span><strong>관리자 호출 '+esc(r.id)+'</strong><small>'+esc(r.line)+' '+esc(r.proc)+'공정 · '+esc(r.callAdmin.by)+'</small></span><time>'+esc(r.callAdmin.at.slice(5))+'</time></button>'+(title==='요청됨'?'<button type="button" class="call-ack" data-ack-call="'+esc(r.id)+'">확인</button>':'<span class="call-notify-state">'+(r.callAdmin.completed?'호출 완료':'확인됨')+'</span>')+'</div>').join('')).join('')||'<div class="admin-empty">호출 요청이 없습니다.</div>';
 };
 $('nfBody').addEventListener('click',e=>{
  const button=e.target.closest('[data-ack-call]');if(!button||!isAdmin())return;e.stopPropagation();
  const r=RECORDS.find(r=>r.id===button.dataset.ackCall);if(!r?.callAdmin)return;
  const next={...acknowledgedCalls,[callKey(r)]:true};try{sessionStorage.setItem('wd82_ack_calls',JSON.stringify(next));}catch(error){window.FxToast.show('확인 상태를 저장하지 못했습니다.');return;}acknowledgedCalls=next;window.renderAdminCallNotifications();
 });
 document.addEventListener('click',e=>{
  const button=e.target.closest('[data-complete-call]');if(!button||!isAdmin())return;e.preventDefault();e.stopPropagation();
  const r=RECORDS.find(r=>r.id===button.dataset.completeCall);if(!pending(r))return;
  const completed={by:window.AUTH_USER.no+' '+window.AUTH_USER.name,at:new Date().toLocaleString('ko-KR',{timeZone:'Asia/Seoul'})};
  completedCalls[r.id+'|'+r.callAdmin.at]=completed;
  try{sessionStorage.setItem('wd82_completed_calls',JSON.stringify(completedCalls));}catch(error){window.FxToast.show('완료 상태를 저장하지 못했습니다. 다시 시도해 주세요.');return;}
  r.callAdmin.completed=completed;render();
 });
 $('nfBody').addEventListener('click',e=>{const target=e.target.closest('[data-admin-go]');if(target){window.prototypeAdminOpen(target.dataset.adminGo);$('notify').classList.remove('on');}});
 const bar=(label,n,max,color,tail)=>`<div class="admin-bar"><span>${esc(label)}</span><div class="admin-bar-track"><i style="width:${max?n/max*100:0}%;background:${color}"></i></div><span class="admin-bar-value">${n}건${tail||''}</span></div>`;

 function trendBadge(current,previous,hasPrevious,percentage=false,inverse=false){
   const baseline=hasPrevious?previous:0,absolute=!percentage&&baseline===0;
   const change=percentage||absolute?current-baseline:(current-baseline)/baseline*100;
   const tone=Math.abs(change)<.05?'neutral':((change>0)!==inverse?'positive':'negative');
   const unit=percentage?'%p':absolute?'건':'%';
   const amount=absolute?change.toLocaleString('ko-KR'):change.toFixed(1);
   const note=(!hasPrevious?'이전 30일 기록 없음 · 0 기준으로 계산 · ':'')+(percentage?'이전 30일 대비 불량률 차이':absolute?'이전 30일 0건 대비 증가량':'이전 30일 대비 증감률');
   return '<span class="trend-badge '+tone+'" title="'+note+'">'+(change>0?'+':'')+amount+unit+'</span>';
 }
 function sparkline(values,id,unit){
   const max=Math.max(1,...values),points=values.map((v,i)=>[4+i*192/29,53-v/max*44]),linePath=points.map((p,i)=>(i?'L':'M')+p.join(' ')).join(' ');
   return `<div class="summary-chart"><svg class="summary-spark" viewBox="0 0 200 60" tabindex="0" role="img" aria-label="지난 30일 일별 추이. 좌우 방향키로 날짜별 수치를 확인합니다." data-unit="${unit}" data-values="${values.join(',')}"><defs><linearGradient id="summary-gradient-${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="currentColor" stop-opacity=".3"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs><path d="${linePath} L196 57 L4 57 Z" fill="url(#summary-gradient-${id})"/><path class="spark-line" d="${linePath}" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><line class="spark-guide" y1="4" y2="57" stroke="currentColor" stroke-dasharray="2 3" visibility="hidden"/><circle class="spark-dot" r="3" fill="currentColor" stroke="var(--surface-soft)" stroke-width="1.5" visibility="hidden"/></svg><div class="spark-tooltip" role="status" hidden></div></div>`;
 }
 function drawSummary(){
   const current=RECORDS.filter(r=>r.date>=summaryStart&&r.date<=summaryEnd),previous=RECORDS.filter(r=>r.date>=previousStart&&r.date<=previousEnd);
   const metrics=[
     {name:'전체 작업',tone:'ok',unit:'건',value:rows=>rows.length,note:'전체 라인 · 전체 공정'},
     {name:'불량률',tone:'ng',unit:'%',value:rows=>rows.length?rows.filter(r=>r.st==='ng').length/rows.length*100:0,note:'결함 '+current.filter(r=>r.st==='ng').length+'건 / 전체 '+current.length+'건',percentage:true,inverse:true},
     {name:'미처리 호출',tone:'hold',unit:'건',value:rows=>rows.filter(pending).length,note:'기간 내 작업의 호출 · 관리자 완료 대기',inverse:true},
     {name:'조치 기록',tone:'purple',unit:'건',value:rows=>rows.filter(r=>r.memo).length,note:'기간 내 작업 · 기록 보유'}
   ];
   // 기록이 없으면 0 기준으로 비교하되, 0으로 나누는 증감률 대신 건수 차이를 표시한다.
   $('adminSummary').innerHTML=metrics.map((m,i)=>{const value=m.value(current),old=m.value(previous),daily=dates.map(d=>m.value(current.filter(r=>r.date===d)));return `<section class="summary-item tone-${m.tone}"><h2>${m.name}</h2><div class="summary-value"><strong>${m.percentage?value.toFixed(1):value.toLocaleString('ko-KR')}<small>${m.unit}</small></strong>${trendBadge(value,old,previous.length>0,m.percentage,m.inverse)}</div><p class="summary-interval">지난 30일</p>${sparkline(daily,i,m.unit)}<p>${m.note}</p></section>`;}).join('')+'<p class="summary-footnote">전체 라인 기준 · 조회 선택과 무관<br>'+summaryStart+' — '+summaryEnd+'<br>기록 없는 날짜는 0건으로 표시'+(!previous.length?'<br>이전 30일 기록 없음 · 0 기준 비교':'<br>증감: 이전 30일 대비')+'</p>';
 }
 function showSpark(svg,index){
   const values=svg.dataset.values.split(',').map(Number),i=Math.min(29,Math.max(0,index)),x=4+i*192/29,y=53-values[i]/Math.max(1,...values)*44;
   svg.dataset.index=i;const dot=svg.querySelector('.spark-dot'),guide=svg.querySelector('.spark-guide');dot.setAttribute('cx',x);dot.setAttribute('cy',y);guide.setAttribute('x1',x);guide.setAttribute('x2',x);dot.setAttribute('visibility','visible');guide.setAttribute('visibility','visible');
   const tip=svg.nextElementSibling;tip.textContent=dates[i].slice(5).replace('-','/')+' · '+(svg.dataset.unit==='%'?values[i].toFixed(1):values[i])+svg.dataset.unit;tip.hidden=false;
 }
 $('adminSummary').addEventListener('pointermove',e=>{const svg=e.target.closest('.summary-spark');if(svg){const box=svg.getBoundingClientRect();showSpark(svg,Math.round(((e.clientX-box.left)/box.width*200-4)/192*29));}});
 $('adminSummary').addEventListener('focusin',e=>{if(e.target.matches('.summary-spark'))showSpark(e.target,29);});
 $('adminSummary').addEventListener('keydown',e=>{if(!e.target.matches('.summary-spark'))return;const i=Number(e.target.dataset.index??29);if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){e.preventDefault();showSpark(e.target,e.key==='Home'?0:e.key==='End'?29:i+(e.key==='ArrowRight'?1:-1));}});
 function hideSpark(svg){svg.querySelector('.spark-dot').setAttribute('visibility','hidden');svg.querySelector('.spark-guide').setAttribute('visibility','hidden');svg.nextElementSibling.hidden=true;}
 $('adminSummary').addEventListener('pointerout',e=>{const svg=e.target.closest('.summary-spark');if(svg&&!svg.contains(e.relatedTarget))hideSpark(svg);});
 $('adminSummary').addEventListener('focusout',e=>{if(e.target.matches('.summary-spark'))hideSpark(e.target);});

 function render(){
   if(!isAdmin())return;
   const scoped=RECORDS.filter(inFilter),rows=scoped.filter(r=>r.date>=start&&r.date<=end),c=count(rows);
   const todo=scoped.filter(pending).sort((a,b)=>(a.date+' '+a.time).localeCompare(b.date+' '+b.time));
   const calls=scoped.filter(r=>r.callAdmin).sort((a,b)=>b.callAdmin.at.localeCompare(a.callAdmin.at));
   $('adminScope').textContent=(line==='all'?'전체 라인':line+'라인')+' · '+(proc==='all'?'전체 공정':proc+'공정')+(worker==='all'?'':' · '+selectedWorker().name+' 담당 범위');
   $('adminRange').textContent=start+' — '+end;
   drawSummary();
   const daily=RECORDS.filter(r=>r.date===demoDate),dc=count(daily),places={};daily.filter(r=>r.st==='ng').forEach(r=>{const key=r.line+' '+r.proc+'공정';places[key]=(places[key]||0)+1;});
   const highest=Math.max(0,...Object.values(places)),leaders=Object.entries(places).filter(([,n])=>n===highest).map(([name])=>name);
   const defectCounts=Object.fromEntries(DEFECTS.map(name=>[name,0]));
   daily.filter(r=>r.st==='ng').forEach(r=>Object.entries(r.p||{}).forEach(([name,value])=>{if(value>=CUT&&name in defectCounts)defectCounts[name]++;}));
   const topCount=Math.max(0,...Object.values(defectCounts)),topTypes=Object.entries(defectCounts).filter(([,n])=>n===topCount).map(([name])=>name);
   const shortList=(items,unit)=>esc(items[0])+(items.length>1?' 외 '+(items.length-1)+unit:'');
   const comparisonRows=RECORDS.filter(r=>r.date>=dateOffset(demoDate,-30)&&r.date<demoDate),average=comparisonRows.filter(r=>r.st==='ng').length/30,delta=Number((dc.ng-average).toFixed(1));
   const comparison=comparisonRows.length?' 이전 30일 일평균 '+average.toFixed(1)+'건 대비 '+(delta===0?'비슷한 수준입니다.':'<strong style="'+(delta>0?'color:var(--ng)':'')+'">'+Math.abs(delta).toFixed(1)+'건 '+(delta>0?'더 많이':'더 적게')+'</strong> 발생했습니다.'):' 이전 30일 기록이 없어 비교할 수 없습니다.';
   const guidance=topCount?'<p>가장 많이 탐지된 유형은 <strong style="color:var(--hold)">'+shortList(topTypes,'종')+'</strong>입니다. <strong style="color:var(--hold)">'+shortList(leaders,'곳')+'</strong>의 결함 작업을 우선 확인하고 설비·용접 조건을 점검해 주세요.</p>':'<p>오늘 탐지된 결함 유형은 없습니다.'+(dc.hold?' 판단 보류 <strong>'+dc.hold+'건</strong>의 분석 근거를 확인해 주세요.':'')+'</p>';
   $('adminDailyBrief').innerHTML=daily.length?'<p>오늘 결함은 <strong style="color:var(--ng)">'+dc.ng+'건</strong> 탐지되었습니다.'+comparison+'</p>'+guidance:'<p>오늘 등록된 작업이 없습니다.</p>';

   window.renderAdminCallNotifications();
   $('adminCallCount').textContent=calls.length+'건';$('adminCalls').innerHTML=calls.length?calls.map(r=>(r.callAdmin.demo?'<span class="admin-sub">시연 예시</span>':'')+callRow(r)).join(''):'<div class="admin-empty">선택한 범위의 관리자 호출이 없습니다.</div>';
   pane.querySelectorAll('[data-admin-line]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.adminLine===line));
   $('adminStatus').innerHTML=window.statusPie(c,true);
   drawAdminDefects();
   const groups=['A','B'].filter(l=>line==='all'||line===l).flatMap(l=>['1','2','3'].filter(p=>(proc==='all'||proc===p)&&workerAllows(l,p)).map(p=>({l,p,c:count(rows.filter(r=>r.line===l+'라인'&&r.proc===p))})));

   $('qualityReadout').textContent='막대에 마우스를 올리거나 Tab으로 선택하면 건수와 비율을 확인할 수 있습니다.';
   $('qualityTooltip').hidden=true;
   const groupWidth=900/Math.max(1,groups.length),barWidth=Math.min(64,groupWidth*.46);
   const grid=[0,25,50,75,100].map(n=>{const y=300-n*2.2;return `<text x="52" y="${y+5}" text-anchor="end" fill="var(--muted)" font-size="14">${n}%</text><path d="M65 ${y} H965" stroke="var(--border)" stroke-dasharray="3 6"/>`;}).join('');
   const stack=[['ng','결함','var(--ng)'],['hold','판단 보류','var(--hold)'],['ok','정상','#39465b']];
   $('adminLines').innerHTML=groups.length?`<svg viewBox="0 0 1000 365" role="group" aria-label="선택 기간 라인·공정별 정상·판단 보류·결함 비율">${grid}${groups.map((g,i)=>{
     const x=65+(i+.5)*groupWidth,left=x-barWidth/2,okRate=g.c.total?(g.c.ok/g.c.total*100).toFixed(1)+'%':'—';
     const description=g.l+'라인 '+g.p+'공정: 정상률 '+okRate+', 정상 '+g.c.ok+'건 · 판단 보류 '+g.c.hold+'건 · 결함 '+g.c.ng+'건 / 전체 '+g.c.total+'건';
     let bottom=300;
     const segments=stack.map(([k,name,fill])=>{const height=g.c.total?g.c[k]/g.c.total*220:0;bottom-=height;return `<rect x="${left}" y="${bottom}" width="${barWidth}" height="${height}" fill="${fill}"/>`;}).join('');
     const cap=`M${left} 300 V90 Q${left} 80 ${left+10} 80 H${left+barWidth-10} Q${left+barWidth} 80 ${left+barWidth} 90 V300 Z`;
     return `<g class="quality-column" tabindex="0" role="img" aria-label="${description}"><rect class="quality-highlight" x="${x-groupWidth*.43}" y="75" width="${groupWidth*.86}" height="230" rx="6" fill="var(--ink)"/><text x="${x}" y="55" text-anchor="middle" fill="var(--ink)" font-size="22" font-weight="600">${okRate}</text>${g.c.total?`<defs><clipPath id="quality-cap-${i}"><path d="${cap}"/></clipPath></defs><g class="quality-stack" style="transform-origin:${x}px 300px"><g clip-path="url(#quality-cap-${i})">${segments}</g></g>`:'<text x="'+x+'" y="194" text-anchor="middle" fill="var(--muted)" font-size="14">데이터 없음</text>'}<text x="${x}" y="329" text-anchor="middle" fill="var(--ink)" font-size="16" font-weight="600">${g.l}라인 ${g.p}공정</text><text x="${x}" y="353" text-anchor="middle" fill="var(--secondary)" font-size="14">전체 ${g.c.total}건</text></g>`;
   }).join('')}</svg>`:'<div class="admin-empty">선택한 작업자의 담당 범위에 해당하는 공정이 없습니다.</div>';
 }
 function showQuality(column){if(!column)return;const tooltip=$('qualityTooltip');tooltip.textContent=column.getAttribute('aria-label');tooltip.hidden=false;$('qualityReadout').textContent=tooltip.textContent;}
 ['mouseover','focusin'].forEach(event=>$('adminLines').addEventListener(event,e=>showQuality(e.target.closest('.quality-column'))));
 ['mouseleave','focusout'].forEach(event=>$('adminLines').addEventListener(event,()=>{$('qualityTooltip').hidden=true;}));

 function drawAdminDefects(){if(!$('adminDefects').clientWidth)return;const rows=RECORDS.filter(r=>inFilter(r)&&r.date>=start&&r.date<=end),counts={};DEFECTS.forEach(d=>counts[d]=0);rows.forEach(r=>Object.entries(r.p).forEach(([k,v])=>{if(v>=CUT&&counts[k]!==undefined)counts[k]++;}));const ranked=DEFECTS.map(d=>[d,counts[d]]).sort((a,b)=>b[1]-a[1]);$('adminDefectRange').textContent=start+' — '+end+' · 작업 '+rows.length+'건';if(!rows.length){$('adminDefects').innerHTML='<div class="admin-empty">해당 기간에 데이터가 없습니다.</div>';return;}const max=Math.max(1,...ranked.map(r=>r[1])),W=Math.max(280,$('adminDefects').clientWidth),perRow=W<480?5:10,chunks=[];for(let i=0;i<ranked.length;i+=perRow)chunks.push(ranked.slice(i,i+perRow));
 $('adminDefects').innerHTML=chunks.map(chunk=>{const step=(W-48)/chunk.length;return `<svg viewBox="0 0 ${W} 295" role="img" aria-label="선택 기간 결함 유형 9종별 기준 초과 건수">${[0,.5,1].map(n=>`<text x="32" y="${225-n*180}" text-anchor="end" fill="#b8c3d1" font-size="12">${(max*n).toFixed(1)}</text><path d="M40 ${220-n*180} H${W-5}" stroke="#394657" stroke-dasharray="3 6"/>`).join('')}${chunk.map(([name,n],i)=>{const x=(40+(i+.5)*step).toFixed(1),h=n/max*180,y=(220-h).toFixed(1),parts=name.split(' ').flatMap(word=>word.match(/.{1,4}/g)||[]);return `<g class="defect-lollipop" tabindex="0" role="img" aria-label="${esc(name)} ${n}건 강조" style="transform-origin:${x}px ${y}px" opacity="${n?1:.34}"><path d="M${x} 220 V${y}" stroke="#39465b" stroke-width="3" stroke-linecap="round"/><circle cx="${x}" cy="${y}" r="7" fill="#ff8077"/><title>${esc(name)} ${n}건</title></g><text x="${x}" y="${(220-h-17).toFixed(1)}" text-anchor="middle" fill="${n?'#fff':'#7d8797'}" font-size="16" font-weight="600">${n}</text><text text-anchor="middle" fill="#e5e7eb" font-size="14">${parts.map((part,j)=>`<tspan x="${x}" y="${245+j*19}">${esc(part)}</tspan>`).join('')}</text>`;}).join('')}</svg>`;}).join('');}
  new MutationObserver(()=>{if(isAdmin()&&$('viewDashboard').style.display!=='none')render();}).observe($('viewDashboard'),{attributes:true,attributeFilter:['style']});
 let defectResize;window.addEventListener('resize',()=>{cancelAnimationFrame(defectResize);defectResize=requestAnimationFrame(()=>{if(isAdmin())drawAdminDefects();});});
 function apply(){line=$('adminLine').value;proc=$('adminProc').value;render();}
 $('adminLine').onchange=$('adminProc').onchange=apply;
 const workerLabel=document.createElement('label');workerLabel.innerHTML='작업자<select id="adminWorker"><option value="all">전체 작업자</option>'+window.AUTH_SEED.filter(u=>u.role==='worker').map(u=>`<option value="${u.no}">${esc(u.name)} · ${u.no}</option>`).join('')+'</select>';
 $('adminFilter').prepend(workerLabel);
 $('adminWorker').onchange=()=>{worker=$('adminWorker').value;$('adminLine').value=$('adminProc').value='all';apply();};
 $('adminPeriod').onchange=()=>{const period=$('adminPeriod').value;if(period==='custom')return;$('adminFrom').value=dateOffset(demoDate,-({today:0,'7':6,'30':29}[period]));$('adminTo').value=demoDate;};
 ['adminFrom','adminTo'].forEach(id=>$(id).onchange=()=>{$('adminPeriod').value='custom';});
 $('adminFilter').onsubmit=e=>{e.preventDefault();if(!$('adminFrom').value||!$('adminTo').value||$('adminFrom').value>$('adminTo').value){$('adminError').textContent='시작일과 종료일을 확인해 주세요.';return;}$('adminError').textContent='';start=$('adminFrom').value;end=$('adminTo').value;apply();};
 pane.addEventListener('click',e=>{const lineButton=e.target.closest('[data-admin-line]');if(lineButton){$('adminLine').value=lineButton.dataset.adminLine;apply();}const go=e.target.closest('[data-admin-go]');if(go)window.prototypeAdminOpen(go.dataset.adminGo);});
 function onAuth(){document.body.classList.toggle('admin-mode',isAdmin());line=proc=worker='all';start=end=demoDate;$('adminWorker').value=$('adminLine').value=$('adminProc').value='all';$('adminFrom').value=$('adminTo').value=demoDate;$('adminPeriod').value='today';$('adminError').textContent='';render();}
 (window.AUTH_HOOKS=window.AUTH_HOOKS||[]).push(onAuth);
 $('logoutBtn').addEventListener('click',()=>document.body.classList.remove('admin-mode'));
 window.addEventListener('prototype-admin-call',()=>render());
 new MutationObserver(()=>render()).observe($('card'),{childList:true});
 onAuth();
})();

;

(()=>{
 const $=id=>document.getElementById(id),allowed=()=>window.AUTH_USER?.role==='admin';
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const key='wd82_shifts',accountKey='wd82_accounts';
 const today=()=>{const p=Object.fromEntries(new Intl.DateTimeFormat('en-US',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(p=>[p.type,p.value]));return p.year+'-'+p.month+'-'+p.day;};
 const offset=(s,n)=>{const d=new Date(s+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);};
 const workers=()=>AUTH_SEED.filter(u=>u.role==='worker');
 const scope=u=>u.role==='admin'?'전체':Object.entries(u.scope).map(([l,ps])=>l+'라인 '+ps.join('·')+'공정').join(' / ');
 const pending=u=>u.role==='admin'?[]:RECORDS.filter(r=>r.model!=='ok'&&!r.memo&&u.scope[r.line[0]]?.includes(r.proc));
 let selected=workers()[0].no,day=today(),month=day.slice(0,7),lastToday=day;
 let shifts,shiftsFailed=false;if(environment.api)shifts=[];else try{shifts=JSON.parse(sessionStorage.getItem(key));}catch{};
 if(environment.api)environment.api.listShifts().then(list=>{shifts=list;apiShifts=list;render();}).catch(()=>{shiftsFailed=true;$('wmStatus').textContent='근무 예정을 서버에서 불러오지 못했습니다.';});
 if(!Array.isArray(shifts)){
   shifts=workers().flatMap((u,i)=>[0,1].map(delta=>({id:'example-'+i+'-'+delta,no:u.no,date:offset(day,delta),start:i%2?'10:00':'09:00',end:i%2?'19:00':'18:00',overnight:false,task:'용접 품질 확인',scope:JSON.parse(JSON.stringify(u.scope)),example:true})));
   try{sessionStorage.setItem(key,JSON.stringify(shifts));}catch{}
 }
 function save(key,value,errorId){try{sessionStorage.setItem(key,JSON.stringify(value));return true;}catch{$(errorId).textContent='이 브라우저에서 저장할 수 없습니다. 저장 권한을 확인해 주세요.';return false;}}
 function accountRows(){
   $('wmAccountCount').textContent='등록 계정 '+AUTH_SEED.length+'개 · 작업자 '+workers().length+'명';
   $('wkBody').innerHTML=AUTH_SEED.map(u=>'<tr class="'+(u.no===selected?'wm-selected':'')+'"><td>'+esc(u.no)+'</td><td><strong>'+esc(u.name)+'</strong></td><td>'+(u.role==='admin'?'관리자':'작업자')+'</td><td>'+esc(scope(u))+'</td><td>'+(u.role==='admin'?'—':'<button type="button" data-wm-tasks="'+u.no+'">'+pending(u).length+'건 보기</button>')+'</td><td><button type="button" data-wm-user="'+u.no+'" aria-pressed="'+(u.no===selected)+'">'+(u.no===selected?'선택됨':'선택')+'</button></td></tr>').join('');
 }
 function shiftRow(s){const u=AUTH_SEED.find(u=>u.no===s.no);return '<div class="wm-shift-row"><strong>'+esc(u?.name||s.no)+'</strong> · '+s.start+'–'+(s.overnight?'다음 날 ':'')+s.end+'<small>'+esc(scope({role:'worker',scope:s.scope}))+' · '+esc(s.task)+(s.example?' · 시연 예시':'')+'</small></div>';}
 function profile(){
   const u=AUTH_SEED.find(u=>u.no===selected);$('wmRole').textContent=u.role==='admin'?'관리자':'작업자';
   $('wmProfile').innerHTML='<div class="wm-profile-name">'+esc(u.name)+'</div><div class="wm-profile-no">사번 '+esc(u.no)+'</div><dl><dt>담당 라인</dt><dd>'+esc(u.role==='admin'?'전체':Object.keys(u.scope).map(l=>l+'라인').join(' / '))+'</dd><dt>담당 공정</dt><dd>'+esc(u.role==='admin'?'전체':Object.values(u.scope).map(ps=>ps.join('·')+'공정').join(' / '))+'</dd></dl>';
   $('wmSelectedDate').textContent=day.replaceAll('-','.');$('wmAddShift').hidden=u.role!=='worker';
   if(u.role!=='worker')$('wmShiftForm').hidden=true;
   const own=shifts.filter(s=>s.no===selected&&s.date===day).sort((a,b)=>a.start.localeCompare(b.start));
   $('wmWorkerShifts').innerHTML=own.length?own.map(shiftRow).join(''):'<p>등록된 근무 예정이 없습니다.</p>';
   const tasks=pending(u);$('wmTaskCount').textContent=u.role==='admin'?'':tasks.length+'건';
   $('wmTasks').innerHTML=u.role==='admin'?'<p>관리자 계정은 담당 공정이 없습니다.</p>':tasks.length?tasks.map(r=>'<button type="button" class="wm-task" data-wm-go="'+esc(r.id)+'"><strong>'+esc(r.id)+'</strong> · '+esc(r.line)+' '+esc(r.proc)+'공정<br>'+esc(r.date+' '+r.time)+'</button>').join(''):'<p>미처리 TASK가 없습니다.</p>';
 }
 function calendar(){
   const [year,mon]=month.split('-').map(Number),first=month+'-01',weekday=new Date(first+'T12:00:00Z').getUTCDay(),days=new Date(Date.UTC(year,mon,0)).getUTCDate(),count=Math.ceil((weekday+days)/7)*7;
   $('wmMonthTitle').textContent=year+'년 '+mon+'월';
   let out='<div class="wm-weekdays">'+['일','월','화','수','목','금','토'].map(d=>'<span>'+d+'</span>').join('')+'</div><div class="wm-grid">';
   for(let i=0;i<count;i++){
     const date=offset(first,i-weekday),items=shifts.filter(s=>s.date===date).sort((a,b)=>a.start.localeCompare(b.start));
     out+='<div class="wm-day '+(date.slice(0,7)!==month?'is-outside ':'')+(date===today()?'is-today ':'')+(date===day?'is-selected':'')+'"><button type="button" class="wm-date" data-wm-date="'+date+'" aria-label="'+date+(date===today()?' 오늘':'')+'" '+(date===today()?'aria-current="date"':'')+'>'+Number(date.slice(8))+'</button>'+items.slice(0,2).map(s=>{const u=AUTH_SEED.find(u=>u.no===s.no);return '<button type="button" class="wm-event '+(s.scope.B?'line-b':'')+'" data-wm-event="'+s.id+'" title="'+esc((s.example?'시연 예시 · ':'')+u?.name+' · '+s.start+'–'+s.end+' · '+s.task)+'">'+s.start+' '+esc(u?.name||s.no)+'</button>';}).join('')+(items.length>2?'<button type="button" class="wm-event" data-wm-date="'+date+'">+'+(items.length-2)+'명 더 보기</button>':'')+'</div>';
   }
   $('wmCalendarGrid').innerHTML=out+'</div>';
   const list=shifts.filter(s=>s.date===day).sort((a,b)=>a.start.localeCompare(b.start));$('wmDayTitle').textContent=day.replaceAll('-','.')+' · 근무 예정 '+list.length+'건';$('wmDayList').innerHTML=list.length?list.map(shiftRow).join(''):'<p>등록된 근무 예정이 없습니다.</p>';
 }
 function render(){if(!allowed())return;accountRows();profile();calendar();}
 function clock(){const current=today();$('wmClock').textContent=new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',year:'numeric',month:'long',day:'numeric',weekday:'short',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(new Date())+' KST';if(current!==lastToday){lastToday=current;if(allowed())calendar();}}
 clock();setInterval(clock,1000);
 $('navWorkers').addEventListener('click',()=>{if(!allowed())return;render();});
 $('wmAddAccount').onclick=()=>{if(!allowed())return;$('wmAccountForm').hidden=false;$('wmNo').focus();};
 $('wmCancelAccount').onclick=()=>{$('wmAccountForm').hidden=true;$('wmAccountError').textContent='';};
 $('wmAccountForm').onsubmit=async e=>{
   e.preventDefault();if(!allowed()||$('wmAccountForm').dataset.saving)return;const no=$('wmNo').value.trim(),name=$('wmName').value.trim(),pw=$('wmPassword').value,line=$('wmLine').value,procs=[...document.querySelectorAll('input[name=wmProc]:checked')].map(e=>e.value);
   if(!/^\d{8}$/.test(no)||AUTH_SEED.some(u=>u.no===no)){$('wmAccountError').textContent='중복되지 않는 8자리 사번을 입력해 주세요.';return;}
   if(!name||/[<>&"']/.test(name)){$('wmAccountError').textContent='이름을 확인해 주세요. < > & 따옴표는 사용할 수 없습니다.';return;}
   if(pw.length<4||!procs.length){$('wmAccountError').textContent='비밀번호는 4자 이상, 담당 공정은 하나 이상 선택해 주세요.';return;}
   let user;const form=$('wmAccountForm'),button=form.querySelector('button[type=submit]');form.dataset.saving='true';button.disabled=true;try{user=await environment.createAccount({no,name,password:pw,scope:{[line]:procs}})}catch(error){$('wmAccountError').textContent=error.message||'계정을 추가하지 못했습니다.';return}finally{delete form.dataset.saving;button.disabled=false}
   // Account creation is handled by the preview server.
   AUTH_SEED.push(user);const option=document.createElement('option');option.value=no;option.textContent=name+' · '+no;$('adminWorker').append(option);
   selected=no;$('wmAccountForm').reset();$('wmAccountForm').hidden=true;$('wmAccountError').textContent='';$('wmStatus').textContent=name+' 계정을 추가했습니다.';render();
 };
 function shiftForm(){if(!allowed())return;$('wmShiftWorker').innerHTML=workers().map(u=>'<option value="'+u.no+'">'+esc(u.name)+' · '+u.no+'</option>').join('');$('wmShiftWorker').value=selected;$('wmShiftDate').value=day;$('wmShiftError').textContent='';$('wmShiftForm').hidden=false;$('wmShiftForm').scrollIntoView({block:'nearest'});$('wmShiftDate').focus();}
 $('wmAddShift').onclick=shiftForm;$('wmCancelShift').onclick=()=>{$('wmShiftForm').hidden=true;};
 $('wmShiftForm').onsubmit=async e=>{
   e.preventDefault();if(!allowed()||$('wmShiftForm').dataset.saving)return;const u=workers().find(u=>u.no===$('wmShiftWorker').value),date=$('wmShiftDate').value,start=$('wmShiftStart').value,end=$('wmShiftEnd').value,overnight=$('wmOvernight').checked,task=$('wmShiftTask').value.trim();
   if(!u||!date||!start||!end||!task||(!overnight&&end<=start)||(overnight&&end>start)){$('wmShiftError').textContent='근무일·업무와 시간을 확인해 주세요. 야간 근무는 야간을 선택해 주세요.';return;}
   const range=s=>[Date.parse(s.date+'T'+s.start+':00+09:00'),Date.parse((s.overnight?offset(s.date,1):s.date)+'T'+s.end+':00+09:00')];
   const item={id:'shift-'+Date.now(),no:u.no,date,start,end,overnight,task,scope:JSON.parse(JSON.stringify(u.scope)),example:false},[from,to]=range(item);
   if(shifts.some(s=>{const [a,b]=range(s);return s.no===u.no&&from<b&&a<to;})){$('wmShiftError').textContent='해당 근무자의 기존 일정과 시간이 겹칩니다.';return;}
   if(environment.api){
     if(shiftsFailed){$('wmShiftError').textContent='근무 예정을 불러오지 못해 저장할 수 없습니다. 새로고침해 주세요.';return;}
     const form=$('wmShiftForm'),button=form.querySelector('button[type=submit]');form.dataset.saving='true';button.disabled=true;
     try{shifts.push(await environment.api.createShift({no:u.no,date,start,end,overnight,task}))}catch(error){$('wmShiftError').textContent=error.message||'근무 예정을 저장하지 못했습니다.';return}finally{delete form.dataset.saving;button.disabled=false}
   }else{if(!save(key,[...shifts,item],'wmShiftError'))return;shifts.push(item);}
   selected=u.no;day=date;month=date.slice(0,7);$('wmShiftForm').reset();$('wmShiftForm').hidden=true;$('wmStatus').textContent='근무 예정을 저장했습니다.';render();$('wmMonthTitle').scrollIntoView({block:'nearest'});
 };
 $('ovWorkers').addEventListener('click',e=>{
   if(!allowed())return;const user=e.target.closest('[data-wm-user],[data-wm-tasks]'),date=e.target.closest('[data-wm-date]'),event=e.target.closest('[data-wm-event]'),go=e.target.closest('[data-wm-go]');
   if(user){selected=user.dataset.wmUser||user.dataset.wmTasks;render();if(user.dataset.wmTasks)$('wmTasks').scrollIntoView({block:'nearest'});}
   if(date){day=date.dataset.wmDate;month=day.slice(0,7);render();}
   if(event){const s=shifts.find(s=>s.id===event.dataset.wmEvent);selected=s.no;day=s.date;render();}
   if(go){window.prototypeAdminOpen(go.dataset.wmGo);}
 });
 function move(n){const [y,m]=month.split('-').map(Number);month=new Date(Date.UTC(y,m-1+n,1)).toISOString().slice(0,7);calendar();}
 $('wmPrev').onclick=()=>move(-1);$('wmNext').onclick=()=>move(1);$('wmToday').onclick=()=>{day=today();month=day.slice(0,7);render();};
})();


;

// 서버 연결 전 시연용: 같은 브라우저의 열린 탭 사이에서 새 호출만 전달한다.
(()=>{
 let channel;try{channel=new BroadcastChannel('wd82-admin-calls');}catch(e){}
 let context,buffer;const seen=new Set();
 function prepare(){
  const AC=window.AudioContext||window.webkitAudioContext;if(!AC)return;
  if(!context){
   context=new AC();buffer=context.createBuffer(1,context.sampleRate*3,context.sampleRate);
   // 관리자 호출음 D8: 튜블러벨 상승 4음, 2.76배 부분음은 더 빨리 사라진다.
   const samples=buffer.getChannelData(0),notes=[[0,587,1.1],[.22,740,1.1],[.44,880,1.1],[.66,1175,1.6]];
   for(let i=0;i<samples.length;i++){
    const t=i/context.sampleRate;let value=0;
    notes.forEach(([start,f,d])=>{const u=t-start;if(u>=0&&u<d){const env=Math.min(u/.015,1)*Math.exp(-3*u/d)*Math.min((d-u)/.045,1),partial=Math.exp(-3*u/(d*.35));value+=.2*env*(Math.sin(2*Math.PI*f*u)+.15*partial*Math.sin(2*Math.PI*f*2.76*u));}});
    samples[i]=value;
   }
  }
  if(context.state==='suspended')context.resume().catch(()=>{});
 }
 // 로그인 등 직접 조작 때 오디오를 준비해 브라우저 자동 재생 제한에 대응한다.
 document.addEventListener('pointerdown',prepare);
 document.addEventListener('keydown',prepare);
 function receive(r){
  if(window.AUTH_USER?.role!=='admin'||!r||typeof r.id!=='string'||!r.callAdmin||typeof r.callAdmin.at!=='string'||typeof r.callAdmin.by!=='string')return;
  const key=r.id+'|'+r.callAdmin.at;if(seen.has(key))return;seen.add(key);
  const existing=RECORDS.find(item=>item.id===r.id);
  if(existing?.callAdmin?.at===r.callAdmin.at&&!existing.callAdmin.demo)return;
  if(existing)existing.callAdmin=r.callAdmin;else RECORDS.unshift(r);
  window.dispatchEvent(new Event('prototype-admin-call'));
  if(context?.state==='running'){const source=context.createBufferSource();source.buffer=buffer;source.connect(context.destination);source.start();}
 }
 if(channel)channel.onmessage=e=>receive(e.data);
 window.prototypeReceiveAdminCall=receive;
 window.prototypeSendAdminCall=r=>{if(window.AUTH_USER?.role==='worker'&&channel)channel.postMessage(r);};
})();

;

(()=>{
  'use strict';
  const q=id=>document.getElementById(id), esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const records=window.RECORDS||[], defects=window.DEFECTS||[];
  const workspace=document.querySelector('.workspace');
  if(!workspace||!records.length)return;
  const storage=(key,fallback)=>{try{const v=JSON.parse(sessionStorage.getItem(key));return v??fallback}catch{return fallback}};
  const persist=(key,v)=>{try{sessionStorage.setItem(key,JSON.stringify(v));return true}catch{return false}};
  const now=()=>new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date()).replace(/\. /g,'-').replace('.','-');
  const stateText=r=>({ok:'정상',ng:'결함',hold:'판단 보류'})[r?.st]||'-';
  const hitDefects=r=>Object.entries(r?.p||{}).filter(([,v])=>Number(v)>=80).sort((a,b)=>b[1]-a[1]).map(([n])=>n);
  const topDefect=r=>Object.entries(r?.p||{}).sort((a,b)=>b[1]-a[1])[0]?.[0]||'-';
  const recordDefects=r=>hitDefects(r).length?hitDefects(r):[topDefect(r)];
  const where=r=>r?`${r.line} ${r.proc}공정`:'-';
  const auth=()=>window.AUTH_USER||null;
  const admin=()=>auth()?.role==='admin';
  const scopedRecords=()=>records.filter(r=>admin()||(window.inScope?window.inScope(r):true));
  const maxDate=[...records].map(r=>r.date).sort().at(-1), minDate=[...records].map(r=>r.date).sort()[0];
  const dateOffset=(s,n)=>{const d=new Date(s+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10)};
  const defaultFrom=dateOffset(maxDate,-6)<minDate?minDate:dateOffset(maxDate,-6);
  const clone=v=>JSON.parse(JSON.stringify(v));
  function imageBox(r,compact=false){return `<div class="mvp3-image-placeholder" role="img" aria-label="${esc(r.id)} 용접 이미지"><span><strong>${esc(r.id)} · 용접 이미지</strong><small>${compact?'해당 작업의 1장 이미지 연결 영역':'실제 이미지 연동 시 해당 작업의 1장 이미지를 자동 표시합니다.'}</small></span></div>`}
  function hideCustom(){q('viewKnowledge')?.classList.remove('is-on');q('viewReports')?.classList.remove('is-on');document.body.classList.remove('mvp3-view-active')}
  function hideBase(){q('viewOperations')?.classList.remove('is-on');['viewResult','viewHistory','viewDashboard'].forEach(id=>{const el=q(id);if(el)el.style.display='none'});const ow=q('ovWorkers');if(ow)ow.style.display='none'}
  function navActive(id){document.querySelectorAll('.topnav .navitem').forEach(el=>el.setAttribute('aria-current','false'));q(id)?.setAttribute('aria-current','page')}
  function leaveCustomForBase(){hideCustom()}
  ['navDashboard','navResult','navHistory','navWorkers'].forEach(id=>q(id)?.addEventListener('click',leaveCustomForBase,true));

  // 기존 비활성 메뉴를 그대로 재사용해 이전 HTML 구조를 건드리지 않는다.
  const navItems=[...document.querySelectorAll('.topnav>div')];
  const oldKnowledge=navItems.find(el=>el.textContent.trim()==='노하우');
  const oldReport=navItems.find(el=>el.textContent.replace(/\s+/g,' ').trim().startsWith('보고서'));
  if(oldKnowledge){oldKnowledge.id='navKnowledge';oldKnowledge.classList.add('navitem');oldKnowledge.textContent='현장 지식';oldKnowledge.style.cursor='pointer';oldKnowledge.style.color='var(--secondary)'}
  if(oldReport){oldReport.id='navReports';oldReport.classList.add('navitem');oldReport.textContent='보고서';oldReport.style.cursor='pointer';oldReport.style.color='var(--secondary)'}

  // 대시보드의 기존 자동 큐는 기능은 그대로 두고 사용자 문구만 합의안에 맞춘다.
  function renamePending(){document.querySelectorAll('.need-head h2').forEach(h=>{if(/확인 필요 작업/.test(h.textContent))h.childNodes[0].textContent='처리 필요 작업'});document.querySelectorAll('.need-head span').forEach(s=>{if(/결함·판단 보류 중 조치가 기록되지 않은 작업/.test(s.textContent))s.textContent='이전 작업에서 처리가 완료되지 않은 항목입니다.'})}
  new MutationObserver(renamePending).observe(workspace,{subtree:true,childList:true});renamePending();

  // ---------- 현장 지식 ----------
  const KKEY='wd82_mvp3_knowledge';
  const knowledgeSeed=[
    {id:'K-001',title:'스패터 반복 발생 시 노즐·가스 조건 확인',source:'W-1046',defects:['스패터'],material:'',thickness:'',current:'',voltage:'',gas:'20 L/min',otherConditions:'',situation:'노즐 끝에 스패터가 많이 붙어 있었고 비드 주변 비산이 증가함.',judgment:'토치 각도와 보호가스 조건을 우선 확인함.',action:'노즐 청소 후 가스 유량을 조정하고 토치 각도를 재설정함.',result:'done',caution:'같은 현상이 반복되면 같은 공정의 앞 작업도 함께 확인.',authorNo:'20240003',authorName:'박수진',date:'2026-09-07 14:20'},
    {id:'K-002',title:'기공 발생 시 가스 유량과 모재 표면 점검',source:'W-1042',defects:['기공'],material:'',thickness:'',current:'',voltage:'',gas:'18 → 20 L/min',otherConditions:'',situation:'기공이 반복되어 보호가스와 모재 표면 상태를 함께 확인함.',judgment:'가스 부족 또는 표면 오염 가능성을 우선 확인.',action:'가스 유량을 올리고 모재 표면을 정리한 뒤 작업함.',result:'done',caution:'가스만 조정하지 말고 노즐과 모재 표면 오염도 함께 확인.',authorNo:'20240003',authorName:'박수진',date:'2026-09-06 16:33'},
    {id:'K-004',title:'과용입 시 전류·속도 조건 확인',source:'',defects:['과용입'],material:'',thickness:'',current:'',voltage:'',gas:'',otherConditions:'',situation:'용입이 깊어 이면 비드가 과하게 나옴.',judgment:'입열량이 높은지 먼저 확인.',action:'용접 전류를 낮추고 용접 속도를 올려 입열량을 조정함.',result:'done',caution:'루트 갭이 넓어졌는지도 함께 확인.',authorNo:'20240002',authorName:'크리스티나',date:'2026-09-04 11:10'},
    {id:'K-005',title:'언더컷 발생 시 토치 각도·위빙 점검',source:'',defects:['언더컷'],material:'',thickness:'',current:'',voltage:'',gas:'',otherConditions:'',situation:'비드 가장자리가 파여 들어감.',judgment:'토치 각도와 위빙 폭을 우선 확인.',action:'토치 각도를 보정하고 위빙 폭을 줄인 뒤 재용접함.',result:'done',caution:'이동 속도가 빨라졌는지도 함께 확인.',authorNo:'20240003',authorName:'박수진',date:'2026-09-03 15:40'},
    {id:'K-003',title:'크레이터 종료부 확인 순서',source:'',defects:['크레이터 균열'],material:'',thickness:'',current:'',voltage:'',gas:'',otherConditions:'종단부 확인',situation:'종단부 크레이터 처리가 빠지면 균열이 반복될 수 있음.',judgment:'용접 종료부의 채움 상태를 먼저 육안 확인.',action:'크레이터 채움 시간을 확인하고 필요 시 설정을 보정.',result:'unchecked',caution:'종료 직전 비드 형상과 크레이터 채움 상태를 반드시 확인.',authorNo:'20240002',authorName:'크리스티나',date:'2026-09-05 10:50'}
  ];
  let knowledge=storage(KKEY,null);if(!Array.isArray(knowledge))knowledge=knowledgeSeed;
  knowledgeSeed.forEach(s=>{if(!knowledge.some(k=>k.id===s.id))knowledge.push(s)});
  let kSelected=knowledge[0]?.id||null,kQuery='',kDefect='전체',kPlace='전체',kAuthor='전체';
  const resultNames={done:'조치 완료',unchecked:'미확인',needed:'조치 필요',waiting:'관리자 응답 대기'};
  // Preserve legacy records without inventing a positive or negative outcome.
  const resultLabel=value=>resultNames[value]||'결과 미기록';
  const resultClass={done:'mvp3-result-ok',unchecked:'mvp3-result-hold',needed:'mvp3-result-ng',waiting:'mvp3-result-hold'};
  const viewKnowledge=document.createElement('section');viewKnowledge.id='viewKnowledge';viewKnowledge.className='mvp3-view';
  viewKnowledge.innerHTML=`<header class="mvp3-page-head"><div><h1>현장 지식</h1><p>숙련자의 판단 기준, 조치 경험과 현장 상황을 기록하고 공유합니다.</p></div><button class="mvp3-btn primary" id="mvp3-k-new">+ 현장 지식 등록</button></header><div class="mvp3-filter"><label>검색<input id="mvp3-k-q" type="text" placeholder="제목, 작업 ID, 작성자, 조치 내용"></label><label>관련 결함<select id="mvp3-k-defect"></select></label><label>라인·공정<select id="mvp3-k-place"></select></label><label>작성자<select id="mvp3-k-author"></select></label></div><div class="mvp3-knowledge-layout"><aside class="mvp3-panel"><div class="mvp3-section-title"><h2>축적된 현장 지식</h2><span class="mvp3-muted" id="mvp3-k-count"></span></div><div class="mvp3-k-list" id="mvp3-k-list"></div></aside><article class="mvp3-panel mvp3-k-detail" id="mvp3-k-detail"></article></div>`;
  workspace.append(viewKnowledge);
  function linkedRecord(k){return k.source?records.find(r=>r.id===k.source):null}
  function kFiltered(){return knowledge.filter(k=>{const r=linkedRecord(k),place=r?where(r):'공정 공통';const hay=[k.title,k.source,k.authorName,k.action,k.situation,k.judgment,k.caution].join(' ').toLowerCase();return(!kQuery||hay.includes(kQuery.toLowerCase()))&&(kDefect==='전체'||(k.defects||[]).includes(kDefect))&&(kPlace==='전체'||place===kPlace)&&(kAuthor==='전체'||k.authorNo===kAuthor)})}
  function refreshKFilters(){const d=q('mvp3-k-defect'),p=q('mvp3-k-place'),a=q('mvp3-k-author');const places=['전체','공정 공통',...[...new Set(records.map(where))].sort()];const authors=[...new Map(knowledge.map(k=>[k.authorNo,k.authorName])).entries()];d.innerHTML=['전체',...defects].map(x=>`<option${x===kDefect?' selected':''}>${esc(x)}</option>`).join('');p.innerHTML=places.map(x=>`<option${x===kPlace?' selected':''}>${esc(x)}</option>`).join('');a.innerHTML='<option value="전체">전체</option>'+authors.map(([no,name])=>`<option value="${esc(no)}"${no===kAuthor?' selected':''}>${esc(name)} · ${esc(no)}</option>`).join('')}
  function renderKList(){refreshKFilters();const list=kFiltered();q('mvp3-k-count').textContent=list.length+'건';q('mvp3-k-list').innerHTML=list.length?list.map(k=>{const r=linkedRecord(k);return `<button class="mvp3-k-item" data-k-id="${esc(k.id)}" aria-pressed="${k.id===kSelected}"><strong>${esc(k.title)}</strong><span>${esc((k.defects||[]).join(', ')||'일반')} · ${esc(r?where(r):'공정 공통')}<br>${esc(k.authorName)} · ${esc(k.date)}</span></button>`}).join(''):'<div class="mvp3-empty" style="padding:36px 10px">조건에 맞는 현장 지식이 없습니다.</div>';if(!list.some(k=>k.id===kSelected))kSelected=list[0]?.id||null;renderKDetail()}
  function canEditK(k){return !!k&&(admin()||auth()?.no===k.authorNo)}
  function openRecord(id){hideCustom();const fn=admin()?window.prototypeAdminOpen:window.prototypeOpen;if(fn)fn(id)}
  function renderKDetail(){const box=q('mvp3-k-detail'),k=knowledge.find(x=>x.id===kSelected);if(!k){box.innerHTML='<div class="mvp3-empty">왼쪽에서 현장 지식을 선택해 주세요.</div>';return}const r=linkedRecord(k);const conditions=[k.material&&`소재 ${k.material}`,k.thickness&&`두께 ${k.thickness}`,k.current&&`전류 ${k.current}`,k.voltage&&`전압 ${k.voltage}`,k.gas&&`가스 ${k.gas}`,k.otherConditions].filter(Boolean).join(' · ')||'기록된 작업 조건 없음';box.innerHTML=`<div class="mvp3-k-head"><div><h2>${esc(k.title)}</h2><div class="mvp3-k-meta">${esc(k.id)} · 작성자 ${esc(k.authorName)} (${esc(k.authorNo)}) · ${esc(k.date)}</div></div>${canEditK(k)?'<button class="mvp3-btn" id="mvp3-k-edit">수정</button>':''}</div>${r?`<div class="mvp3-record-card">${imageBox(r,true)}<div><dl><dt>작업 ID</dt><dd>${esc(r.id)}</dd><dt>일시</dt><dd>${esc(r.date+' '+r.time)}</dd><dt>라인·공정</dt><dd>${esc(where(r))}</dd><dt>판정</dt><dd>${esc(stateText(r))}</dd><dt>결함</dt><dd>${esc(recordDefects(r).join(', '))}</dd></dl><div class="mvp3-row end" style="margin-top:12px"><button class="mvp3-btn" id="mvp3-k-record">작업 상세보기</button></div></div></div>`:'<p class="mvp3-muted" style="margin:18px 0">특정 용접건과 연결되지 않은 현장 환경 지식입니다.</p>'}<div class="mvp3-k-block"><h3>관련 결함</h3><p>${esc((k.defects||[]).join(', ')||'미지정')}</p></div><div class="mvp3-k-block"><h3>작업 조건</h3><p>${esc(conditions)}</p></div><div class="mvp3-k-block"><h3>현장 상황</h3><p>${esc(k.situation||'기록 없음')}</p></div><div class="mvp3-k-block"><h3>판단 / 확인 내용</h3><p>${esc(k.judgment||'기록 없음')}</p></div><div class="mvp3-k-block"><h3>실제 조치</h3><p>${esc(k.action||'기록 없음')}</p></div><div class="mvp3-k-block"><h3>조치 결과</h3><span class="mvp3-result-chip ${resultClass[k.result]||'mvp3-result-hold'}">${esc(resultLabel(k.result))}</span></div><div class="mvp3-k-block"><h3>다음 작업자 주의사항</h3><p>${esc(k.caution||'기록 없음')}</p></div>`;q('mvp3-k-edit')?.addEventListener('click',()=>renderKForm(k));q('mvp3-k-record')?.addEventListener('click',()=>openRecord(r.id))}
  function recordOptions(selected){return scopedRecords().slice().sort((a,b)=>(b.date+b.time).localeCompare(a.date+a.time)).map(r=>`<option value="${esc(r.id)}"${r.id===selected?' selected':''}>${esc(r.id+' · '+where(r)+' · '+stateText(r))}</option>`).join('')}
  function renderLinkedPreview(source){const r=records.find(x=>x.id===source),box=q('mvp3-k-linked-preview');if(!box)return;box.innerHTML=r?`<div class="mvp3-record-card" style="grid-template-columns:180px 1fr;margin:0">${imageBox(r,true)}<div><dl><dt>작업 ID</dt><dd>${esc(r.id)}</dd><dt>일시</dt><dd>${esc(r.date+' '+r.time)}</dd><dt>라인·공정</dt><dd>${esc(where(r))}</dd><dt>판정</dt><dd>${esc(stateText(r))}</dd><dt>결함</dt><dd>${esc(recordDefects(r).join(', '))}</dd></dl><div class="mvp3-row end" style="margin-top:10px"><button type="button" class="mvp3-btn" id="mvp3-k-form-record">작업 상세보기</button></div></div></div>`:'<p class="mvp3-muted">작업을 선택하면 이미지와 판정 정보를 확인할 수 있습니다.</p>';q('mvp3-k-form-record')?.addEventListener('click',()=>openRecord(r.id))}
  function renderKForm(k=null,prelinked=''){const box=q('mvp3-k-detail'),linked=!!(k?.source||prelinked),source=k?.source||prelinked||'';box.innerHTML=`<div class="mvp3-k-head"><div><h2>${k?'현장 지식 수정':'현장 지식 등록'}</h2><div class="mvp3-k-meta">작성자 ${esc(k?.authorName||auth()?.name||'-')} · 확인 가능한 조건만 입력하세요.</div></div></div><form id="mvp3-k-form" style="margin-top:18px"><div class="mvp3-radio-row"><label><input type="radio" name="rtype" value="linked"${linked?' checked':''}> 특정 용접건과 연결</label><label><input type="radio" name="rtype" value="general"${linked?'':' checked'}> 현장 환경 지식</label></div><div id="mvp3-k-link-area"${linked?'':' hidden'}><label style="margin-bottom:12px">관련 작업<select name="source"><option value="">작업 선택</option>${recordOptions(source)}</select></label><div id="mvp3-k-linked-preview" style="margin-bottom:16px"></div></div><div class="mvp3-k-form-grid"><label class="full">제목 *<input name="title" required maxlength="100" value="${esc(k?.title||'')}" placeholder="어떤 상황에서 도움이 되는 경험인가요?"></label><div class="full" role="group" aria-label="관련 결함" style="display:flex;flex-direction:column;gap:7px;color:var(--secondary);font-size:13px">관련 결함<div class="mvp3-row" style="padding:9px 0">${defects.map(d=>`<label style="flex-direction:row;align-items:center;color:var(--ink)"><input type="checkbox" name="defects" value="${esc(d)}"${(k?.defects||[]).includes(d)?' checked':''}> ${esc(d)}</label>`).join('')}</div></div><label>소재<input name="material" value="${esc(k?.material||'')}" placeholder="예: Fe410"></label><label>두께<input name="thickness" value="${esc(k?.thickness||'')}" placeholder="예: 3 mm"></label><label>전류<input name="current" value="${esc(k?.current||'')}" placeholder="예: 185 A"></label><label>전압<input name="voltage" value="${esc(k?.voltage||'')}" placeholder="예: 21 V"></label><label>가스<input name="gas" value="${esc(k?.gas||'')}" placeholder="예: 20 L/min"></label><label>기타 조건<input name="otherConditions" value="${esc(k?.otherConditions||'')}"></label><label class="full">현장 상황<textarea name="situation" placeholder="당시 작업 상태나 주변 상황">${esc(k?.situation||'')}</textarea></label><label class="full">판단 / 확인 내용<textarea name="judgment" placeholder="확인한 원인 후보나 판단 근거">${esc(k?.judgment||'')}</textarea></label><label class="full">실제 조치 *<textarea name="action" required placeholder="실제로 수행한 조치를 작성하세요.">${esc(k?.action||'')}</textarea></label><label>조치 결과<select name="result" required><option value="" disabled${resultNames[k?.result]?'':' selected'}>조치 결과 선택</option>${Object.entries(resultNames).map(([v,n])=>`<option value="${v}"${(k?.result||'unknown')===v?' selected':''}>${n}</option>`).join('')}</select></label><label class="span2">다음 작업자 주의사항<textarea name="caution" placeholder="같은 상황에서 다음 작업자가 확인할 점">${esc(k?.caution||'')}</textarea></label></div><div class="mvp3-row end" style="margin-top:18px"><button type="button" class="mvp3-btn" id="mvp3-k-cancel">취소</button><button type="submit" class="mvp3-btn primary">현장 지식 저장</button></div></form>`;const form=q('mvp3-k-form'),linkArea=q('mvp3-k-link-area'),sourceSelect=form.elements.source;const updateType=()=>{const l=form.elements.rtype.value==='linked';linkArea.hidden=!l;if(l)renderLinkedPreview(sourceSelect.value)};form.querySelectorAll('[name=rtype]').forEach(x=>x.onchange=updateType);sourceSelect.onchange=()=>renderLinkedPreview(sourceSelect.value);updateType();q('mvp3-k-cancel').onclick=()=>renderKDetail();form.onsubmit=e=>{e.preventDefault();const fd=new FormData(form),rtype=fd.get('rtype'),src=rtype==='linked'?String(fd.get('source')||''):'';if(rtype==='linked'&&!src){window.FxToast.show('연결할 작업을 선택해 주세요.');return}const item={id:k?.id||'K-'+String(Date.now()).slice(-6),title:String(fd.get('title')||'').trim(),source:src,defects:fd.getAll('defects'),material:String(fd.get('material')||''),thickness:String(fd.get('thickness')||''),current:String(fd.get('current')||''),voltage:String(fd.get('voltage')||''),gas:String(fd.get('gas')||''),otherConditions:String(fd.get('otherConditions')||''),situation:String(fd.get('situation')||''),judgment:String(fd.get('judgment')||''),action:String(fd.get('action')||''),result:String(fd.get('result')||''),caution:String(fd.get('caution')||''),authorNo:k?.authorNo||auth()?.no||'',authorName:k?.authorName||auth()?.name||'',date:now()};if(!resultNames[item.result]){window.FxToast.show('조치 결과를 선택해 주세요.');return}if(!item.title||!item.action){window.FxToast.show('제목과 실제 조치 내용을 입력해 주세요.');return}knowledge=[item,...knowledge.filter(x=>x.id!==item.id)];persist(KKEY,knowledge);kSelected=item.id;renderKList()}}
  q('mvp3-k-new').onclick=()=>renderKForm();q('mvp3-k-list').onclick=e=>{const b=e.target.closest('[data-k-id]');if(b){kSelected=b.dataset.kId;renderKList()}};q('mvp3-k-q').oninput=e=>{kQuery=e.target.value;renderKList()};q('mvp3-k-defect').onchange=e=>{kDefect=e.target.value;renderKList()};q('mvp3-k-place').onchange=e=>{kPlace=e.target.value;renderKList()};q('mvp3-k-author').onchange=e=>{kAuthor=e.target.value;renderKList()};
  window.openKnowledge=id=>{kQuery='';kDefect='전체';kPlace='전체';kAuthor='전체';kSelected=id;showKnowledge();renderKDetail()};
  function showKnowledge(prelinked=''){hideBase();q('viewReports')?.classList.remove('is-on');viewKnowledge.classList.add('is-on');document.body.classList.add('mvp3-view-active');navActive('navKnowledge');renderKList();if(prelinked)renderKForm(null,prelinked);window.scrollTo(0,0)}
  q('navKnowledge')?.addEventListener('click',()=>showKnowledge());

  // 분석 결과의 기존 '노하우 남기기' 진입점을 현장 지식 등록으로 연결.
  const leaveButton=[...document.querySelectorAll('#viewResult .page-heading span')].find(x=>x.textContent.trim()==='노하우 남기기');
  if(leaveButton){leaveButton.textContent='현장 지식 추가하기';leaveButton.id='mvp3-add-from-result';leaveButton.setAttribute('role','button');leaveButton.tabIndex=0;leaveButton.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();leaveButton.click()}};leaveButton.classList.add('hit');leaveButton.style.cursor='pointer';leaveButton.onclick=()=>showKnowledge(q('hId')?.textContent.trim()||'')}

  // ---------- 보고서 ----------
  const RKEY='wd82_mvp3_reports';let reportHistory=storage(RKEY,[]);if(!Array.isArray(reportHistory))reportHistory=[];
  const reportTitles={quality:'품질 현황 보고서',performance:'품질 목표 대비 실적 보고서',nonconformance:'불량·부적합 보고서',notice:'부적합 통보서',change:'변동점 관리 보고서'};
  const reportPurposes={quality:'선택 기간의 검사·정상·결함·보류 현황과 품질 추세를 검토합니다.',performance:'선택 기간의 품질 목표와 실제 불량률을 비교하고 문제점·대응 계획을 검토합니다.',nonconformance:'선택한 불량 작업의 발생 내용, 원인 후보와 조치 현황을 정리합니다.',notice:'불량 발생 사실과 대상·수량을 정리하고 관련 담당자에게 요구사항을 전달합니다.',change:'설비·자재·작업 조건이 바뀐 시점 앞뒤 10건의 불량률과 판정 결과를 비교합니다.'};
  const cfg={group:'regular',type:'quality',from:defaultFrom,to:maxDate,place:'전체',purpose:reportPurposes.quality,issueIds:[],repIds:[],target:''};let draft=null;
  const viewReports=document.createElement('section');viewReports.id='viewReports';viewReports.className='mvp3-view';viewReports.innerHTML=`<header class="mvp3-page-head"><div><h1>보고서</h1><p>누적 품질 데이터와 선택한 용접건을 바탕으로 AI 초안을 만들고 구역별로 검토합니다.</p></div></header><div class="mvp3-report-groups"><button class="mvp3-type-card" data-rgroup="regular" aria-pressed="true"><strong>정기 품질 보고</strong><span>기간 동안 쌓인 품질 현황과 목표 대비 실적을 집계합니다.</span></button><button class="mvp3-type-card" data-rgroup="issue" aria-pressed="false"><strong>불량·이슈 보고</strong><span>특정 용접건 한 건 또는 여러 건을 선택해 상세 보고서를 만듭니다.</span></button></div><section class="mvp3-panel" id="mvp3-report-config"></section><div class="mvp3-report-work"><article class="mvp3-doc" id="mvp3-report-doc"></article><aside class="mvp3-panel mvp3-history"><div class="mvp3-section-title"><h2>최근 보고서</h2><span class="mvp3-muted" id="mvp3-report-history-count"></span></div><div class="mvp3-history-list" id="mvp3-report-history"></div></aside></div>`;workspace.append(viewReports);
  const picker=document.createElement('dialog');picker.id='mvp3-picker';picker.className='mvp3-dialog';picker.innerHTML=`<div class="mvp3-dialog-head"><h2 id="mvp3-picker-title">용접건 선택</h2><button class="mvp3-btn" id="mvp3-picker-x">닫기</button></div><div class="mvp3-dialog-body"><div class="mvp3-picker-filter"><label>시작일<input id="mvp3-p-from" type="date"></label><label>종료일<input id="mvp3-p-to" type="date"></label><label>라인·공정<select id="mvp3-p-place"></select></label><label>결함<select id="mvp3-p-defect"></select></label><label>상태<select id="mvp3-p-state"><option value="all">전체</option><option value="ng">결함</option><option value="hold">판단 보류</option></select></label><label class="wide">작업 ID<input id="mvp3-p-id" type="text" placeholder="W-1055"></label></div><div class="mvp3-picker-table"><table><thead><tr><th style="width:42px"></th><th>작업 ID</th><th>일시</th><th>라인·공정</th><th>상태</th><th>주요 결함</th><th>조치</th></tr></thead><tbody id="mvp3-p-rows"></tbody></table></div></div><div class="mvp3-dialog-foot"><span class="mvp3-muted" id="mvp3-p-count" style="margin-right:auto"></span><button class="mvp3-btn" id="mvp3-p-cancel">취소</button><button class="mvp3-btn primary" id="mvp3-p-apply">선택 완료</button></div>`;document.body.append(picker);
  const preview=document.createElement('dialog');preview.id='mvp3-preview';preview.className='mvp3-dialog';preview.innerHTML='<div class="mvp3-dialog-head"><h2>PDF 미리보기 · A4</h2><button class="mvp3-btn" id="mvp3-preview-x">닫기</button></div><div class="mvp3-dialog-body" id="mvp3-preview-body"></div>';document.body.append(preview);q('mvp3-preview-x').onclick=()=>preview.close();q('mvp3-picker-x').onclick=q('mvp3-p-cancel').onclick=()=>picker.close();
  let pickerMode='issue',pickerSet=new Set();
  function places(){return ['전체',...[...new Set(records.map(where))].sort()]}
  function renderReportConfig(){document.querySelectorAll('[data-rgroup]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.rgroup===cfg.group));const types=cfg.group==='regular'?['quality','performance','change']:['nonconformance','notice'];if(!types.includes(cfg.type)){cfg.type=types[0];cfg.purpose=reportPurposes[cfg.type]}const targetText=cfg.group==='issue'?(cfg.issueIds.length?cfg.issueIds.map(id=>records.find(r=>r.id===id)).filter(Boolean).map(r=>`${r.id} · ${where(r)}`).join(' / '):'선택된 용접건이 없습니다.'):(cfg.repIds.length?`대표 불량 사례 ${cfg.repIds.length}건 선택됨`:'대표 불량 사례는 선택 사항입니다.');q('mvp3-report-config').innerHTML=`<div class="mvp3-section-title"><div><h2>작성 조건</h2></div></div><div class="mvp3-config-grid"><label>보고서 종류<select id="mvp3-r-type">${types.map(t=>`<option value="${t}"${t===cfg.type?' selected':''}>${reportTitles[t]}</option>`).join('')}</select></label>${cfg.group==='regular'?(cfg.type==='change'?`<label>변경 시점<input id="mvp3-r-changeat" type="datetime-local" value="${esc(cfg.changeAt||defaultChangeAt())}"></label><label>변경 내용<input id="mvp3-r-change" type="text" value="${esc(cfg.change||'')}" placeholder="예: 와이어 로트 교체, 지그 교체"></label>`:`<label>시작일<input id="mvp3-r-from" type="date" value="${cfg.from}"></label><label>종료일<input id="mvp3-r-to" type="date" value="${cfg.to}"></label>`)+`<label>라인·공정<select id="mvp3-r-place">${places().map(p=>`<option${p===cfg.place?' selected':''}>${esc(p)}</option>`).join('')}</select></label>`:'<div></div><div></div><div></div>'}<label class="wide">작성 목적<textarea id="mvp3-r-purpose" rows="2">${esc(cfg.purpose)}</textarea></label>${cfg.type==='performance'?`<label>공정 불량률 목표 (%)<input id="mvp3-r-target" type="number" min="0" max="100" step="0.1" value="${esc(cfg.target)}" placeholder="예: 5"></label>`:'<div></div>'}<label class="full">${cfg.group==='issue'?'대상 용접건':'대표 불량 사례 (선택)'}<div class="mvp3-target-box"><span>${esc(targetText)}</span><button type="button" class="mvp3-btn" id="mvp3-r-pick">${cfg.group==='issue'?'용접건 선택':'대표 사례 선택'}</button></div></label></div><div class="mvp3-config-footer"><span class="mvp3-muted">${cfg.group==='issue'?'1건 또는 여러 건 선택 가능 · 선택 작업의 이미지 1장씩 자동 첨부':'대표 사례는 최대 5건 · 선택하지 않아도 보고서 생성 가능'}</span><button type="button" class="mvp3-btn primary" id="mvp3-r-generate">AI 초안 생성</button></div>`;q('mvp3-r-type').onchange=e=>{cfg.type=e.target.value;cfg.purpose=reportPurposes[cfg.type];renderReportConfig()};q('mvp3-r-purpose').oninput=e=>cfg.purpose=e.target.value;q('mvp3-r-from')&&(q('mvp3-r-from').onchange=e=>cfg.from=e.target.value);q('mvp3-r-to')&&(q('mvp3-r-to').onchange=e=>cfg.to=e.target.value);q('mvp3-r-place')&&(q('mvp3-r-place').onchange=e=>cfg.place=e.target.value);q('mvp3-r-target')&&(q('mvp3-r-target').oninput=e=>cfg.target=e.target.value);q('mvp3-r-pick').onclick=()=>openPicker(cfg.group==='issue'?'issue':'representative');q('mvp3-r-changeat')&&(q('mvp3-r-changeat').onchange=e=>cfg.changeAt=e.target.value);q('mvp3-r-change')&&(q('mvp3-r-change').oninput=e=>cfg.change=e.target.value);q('mvp3-r-generate').onclick=async function(){if(this.disabled)return;this.disabled=true;const badge=document.createElement('span');badge.className='fx-generating';badge.setAttribute('role','status');badge.innerHTML='<i class=fx-spinner aria-hidden=true></i> 생성 중';this.before(badge);try{await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));generateDraft()}finally{badge.remove();this.disabled=false}}}
  document.querySelectorAll('[data-rgroup]').forEach(b=>b.onclick=()=>{cfg.group=b.dataset.rgroup;cfg.type=cfg.group==='regular'?'quality':'nonconformance';cfg.purpose=reportPurposes[cfg.type];draft=null;renderReportConfig();renderReportDoc()});
  function byTime(a,b){return (a.date+a.time).localeCompare(b.date+b.time)}
  function defaultChangeAt(){const all=records.slice().sort(byTime),m=all[Math.floor(all.length/2)];return m?m.date+'T'+m.time:maxDate+'T00:00'}
  function changeSplit(){const at=(cfg.changeAt||defaultChangeAt()).replace('T',''),all=records.filter(r=>cfg.place==='전체'||where(r)===cfg.place).sort(byTime);return{before:all.filter(r=>r.date+r.time<at).slice(-10),after:all.filter(r=>r.date+r.time>=at).slice(0,10)}}
  function rowsForRegular(){if(cfg.type==='change'){const sp=changeSplit();return[...sp.before,...sp.after]}return records.filter(r=>r.date>=cfg.from&&r.date<=cfg.to&&(cfg.place==='전체'||where(r)===cfg.place))}
  function counts(rows){return{total:rows.length,ok:rows.filter(r=>r.st==='ok').length,ng:rows.filter(r=>r.st==='ng').length,hold:rows.filter(r=>r.st==='hold').length}}
  function topDefects(rows,limit=5){return defects.map(name=>({name,n:rows.filter(r=>r.st==='ng'&&Number(r.p?.[name]||0)>=80).length})).filter(x=>x.n).sort((a,b)=>b.n-a.n).slice(0,limit)}
  function topProcesses(rows,limit=4){return [...new Set(rows.map(where))].map(name=>{const rr=rows.filter(r=>where(r)===name),c=counts(rr);return{name,...c,rate:c.total?c.ng/c.total*100:0}}).sort((a,b)=>b.rate-a.rate).slice(0,limit)}
  function relevantKnowledge(rows){const ds=new Set(rows.flatMap(recordDefects));return knowledge.filter(k=>(k.defects||[]).some(d=>ds.has(d))).slice(0,5)}
  function buildSections(type,rows){const c=counts(rows),rate=c.total?c.ng/c.total*100:0,td=topDefects(rows),tp=topProcesses(rows),issues=rows.filter(r=>r.st!=='ok'),actions=rows.filter(r=>r.memo?.text),ks=relevantKnowledge(rows),base=rows.slice(0,8).map(r=>r.id),issueIds=issues.slice(0,8).map(r=>r.id);if(type==='quality')return[{title:'01 품질 현황 요약',text:`선택 기간 작업 ${c.total}건 중 정상 ${c.ok}건, 결함 ${c.ng}건, 판단 보류 ${c.hold}건입니다. 결함률은 ${rate.toFixed(1)}%이며 판단 보류는 결함 건수에 포함하지 않았습니다.`,evidence:base},{title:'02 주요 결함 및 공정 현황',text:`${td.length?'주요 결함은 '+td.map(x=>`${x.name} ${x.n}건`).join(', ')+'입니다.':'표시 기준을 초과한 결함이 없습니다.'}\n${tp.length?'공정별로는 '+tp.map(x=>`${x.name} 결함률 ${x.rate.toFixed(1)}%`).join(' / ')+' 순으로 확인됩니다.':'공정별 비교 대상이 없습니다.'}`,evidence:issueIds},{title:'03 기간별 품질 추세',text:`선택 기간 ${cfg.from} ~ ${cfg.to}의 누적 판정 이력을 기준으로 작성했습니다. 결함 ${c.ng}건과 판단 보류 ${c.hold}건의 발생 시점과 공정 분포를 함께 확인할 필요가 있습니다.`,evidence:base},{title:'04 주요 변화 및 검토 의견',text:`${td[0]?`${td[0].name} 발생이 가장 많이 확인되어 해당 결함이 집중된 라인·공정과 작업 조건을 우선 검토하는 것이 필요합니다.`:'특이 결함 증가는 확인되지 않았습니다.'} 판단 보류 ${c.hold}건은 최종 판단이 필요한 항목입니다.`,evidence:issueIds}];if(type==='change'){const sp=changeSplit(),b=counts(sp.before),a=counts(sp.after),br=b.total?b.ng/b.total*100:0,ar=a.total?a.ng/a.total*100:0,diff=ar-br,top=rr=>topDefects(rr,2).map(x=>`${x.name} ${x.n}건`).join(', ')||'없음',cell='style="border:1px solid var(--border);padding:6px 10px;text-align:left"',tr=(k,x,y)=>`<tr><th ${cell}>${k}</th><td ${cell}>${esc(String(x))}</td><td ${cell}>${esc(String(y))}</td></tr>`,tbl=`<table style="border-collapse:collapse;width:100%;margin:10px 0;font-size:15px"><tr><th ${cell}>항목</th><th ${cell}>변경 전 ${b.total}건</th><th ${cell}>변경 후 ${a.total}건</th></tr>${tr('정상',b.ok+'건',a.ok+'건')}${tr('결함',b.ng+'건',a.ng+'건')}${tr('판단 보류',b.hold+'건',a.hold+'건')}${tr('불량률',br.toFixed(1)+'%',ar.toFixed(1)+'%')}${tr('주요 결함',top(sp.before),top(sp.after))}</table>`;return[{title:'01 변동 내용',text:`변경 내용: ${cfg.change||'[확인 필요]'}\n변경 시점: ${(cfg.changeAt||defaultChangeAt()).replace('T',' ')}\n비교 범위: ${cfg.place} · 변경 전 ${b.total}건 / 변경 후 ${a.total}건`,evidence:[]},{title:'02 변경 전후 비교',text:`변경 전 불량률 ${br.toFixed(1)}%, 변경 후 불량률 ${ar.toFixed(1)}%입니다. (판단 보류는 결함에 포함하지 않음)`,table:tbl,evidence:rows.map(r=>r.id)},{title:'03 검토 의견',text:Math.abs(diff)<0.05?'변경 전후 불량률 차이가 없습니다. 변경 후 판단 보류 건만 추가로 확인합니다.':diff>0?`변경 후 불량률이 ${diff.toFixed(1)}%p 높아졌습니다. 이번 변경과 결함 증가의 관련성을 담당자가 확인해야 합니다. 시스템은 원인을 확정하지 않습니다.`:`변경 후 불량률이 ${(-diff).toFixed(1)}%p 낮아졌습니다. 같은 변경을 다른 라인·공정에 적용할지 검토할 수 있습니다.`,evidence:sp.after.filter(r=>r.st!=='ok').map(r=>r.id)}]}if(type==='performance'){const target=cfg.target===''?null:Number(cfg.target),judge=target===null?'목표값이 입력되지 않아 목표 대비 평가는 [확인 필요]입니다.':rate<=target?`실적 불량률 ${rate.toFixed(1)}%로 목표 ${target}% 이내입니다.`:`실적 불량률 ${rate.toFixed(1)}%로 목표 ${target}%보다 ${(rate-target).toFixed(1)}%p 높습니다.`;return[{title:'01 공정 불량률 목표·실적',text:`${judge}\n선택 기간 전체 ${c.total}건, 결함 ${c.ng}건, 판단 보류 ${c.hold}건입니다.`,evidence:base},{title:'02 고객 품질 불만',text:'현재 서비스 데이터에는 고객 품질 불만 기록이 연결되어 있지 않아 [확인 필요]입니다. 실제 운영 시 외부 품질 이슈 또는 고객 불만 데이터를 입력해 보완합니다.',evidence:[]},{title:'03 당기 문제점·대응 계획',text:`${td[0]?`당기 주요 문제는 ${td[0].name} ${td[0].n}건입니다.`:'당기 주요 결함 집중 현상은 확인되지 않았습니다.'} ${ks[0]?`관련 현장 지식 「${ks[0].title}」을 참고해 작업 조건과 조치 경험을 검토할 수 있습니다.`:'관련 현장 지식이 충분하지 않습니다.'}`,evidence:issueIds},{title:'04 전기 대응 실적',text:`현재 선택 기간의 조치 기록은 ${actions.length}건입니다. 전기 대비 완료 실적은 별도 기간 비교 데이터가 없어 [확인 필요]입니다.`,evidence:actions.slice(0,8).map(r=>r.id)}]}
    if(type==='nonconformance'){const ids=rows.map(r=>r.id).join(', '),def=td.map(x=>`${x.name} ${x.n}건`).join(', ')||issues.flatMap(recordDefects).slice(0,5).join(', ');return[{title:'01 부적합 대상 및 발생 내용',text:`대상 작업은 ${ids}이며, ${[...new Set(rows.map(where))].join(', ')}에서 발생했습니다. 주요 판정은 ${def||'확인 필요'}입니다.`,evidence:base},{title:'02 판정 결과 및 발생 현황',text:`선택 작업 ${c.total}건 중 결함 ${c.ng}건, 판단 보류 ${c.hold}건, 정상 ${c.ok}건입니다. 선택된 각 작업의 모델 판정과 확률을 근거로 현황을 정리했습니다.`,evidence:base},{title:'03 원인 분석',text:`${td[0]?`${td[0].name}이 주요 결함으로 확인됩니다.`:'주요 결함을 특정하기 어렵습니다.'} 시스템은 원인을 확정하지 않으며, 과거 조치 기록과 현장 지식을 바탕으로 작업 조건·토치 상태·가스 조건 등 원인 후보를 작업자가 검토해야 합니다.${ks.length?' 관련 현장 지식: '+ks.map(k=>k.title).join(' / '):''}`,evidence:issueIds},{title:'04 시정조치 및 처리방안',text:actions.length?actions.map(r=>`${r.id}: ${r.memo.text}`).join('\n'):'선택 작업에 저장된 조치 내용이 없습니다. 실제 조치를 수행한 뒤 조치 기록을 남겨 주세요.',evidence:actions.map(r=>r.id)},{title:'05 재발방지 대책',text:ks.length?ks.map(k=>`${k.title}: ${k.caution||k.action}`).join('\n'):'연결된 현장 지식이 부족합니다. 이번 작업에서 확인된 조건과 조치 경험을 현장 지식으로 축적하는 것을 권장합니다.',evidence:issueIds},{title:'06 조치 확인 및 처리 현황',text:`선택 작업 중 조치 기록이 있는 건은 ${actions.length}건, 아직 조치 기록이 없는 건은 ${rows.filter(r=>!r.memo).length}건입니다. 조치 기록이 저장된 작업은 현재 서비스 기준으로 처리 완료로 봅니다.`,evidence:base}]}if(type==='notice')return[{title:'01 수신·발신 정보',text:`발신: 품질관리 담당자 ${auth()?.name||'관리자'}\n수신 업체·담당자: [확인 필요]`,evidence:[]},{title:'02 발생 일자·장소',text:rows.map(r=>`${r.id} · ${r.date} ${r.time} · ${where(r)}`).join('\n'),evidence:base},{title:'03 불량 내용·대상 목록',text:rows.map(r=>`${r.id}: ${stateText(r)} · ${recordDefects(r).join(', ')}`).join('\n'),evidence:base},{title:'04 수량·손실금액',text:`대상 작업 ${rows.length}건입니다. 실제 불량 제품 수량과 손실금액은 서비스 판정 건수만으로 확정할 수 없어 [확인 필요]입니다.`,evidence:base},{title:'05 요구사항·회신 기한',text:'요청 조치: [관리자 입력 필요]\n회신 기한: [관리자 입력 필요]\n통보 대상과 요구사항을 확인한 뒤 확정해 주세요.',evidence:[]}];return[]}
  function newDocNo(type){const p={quality:'QR',performance:'QP',change:'QC',nonconformance:'NCR',notice:'NCN'}[type];return `${p}-${new Date().getFullYear()}-${String(Date.now()).slice(-4)}`}
  function generateDraft(){const rows=cfg.group==='regular'?rowsForRegular():cfg.issueIds.map(id=>records.find(r=>r.id===id)).filter(Boolean);if(cfg.group==='issue'&&!rows.length){window.FxToast.show('보고서에 포함할 용접건을 먼저 선택해 주세요.');return}if(cfg.group==='regular'&&!rows.length){window.FxToast.show('선택한 기간과 공정에 해당하는 작업이 없습니다.');return}draft={id:newDocNo(cfg.type),type:cfg.type,group:cfg.group,title:reportTitles[cfg.type],purpose:cfg.purpose,from:cfg.group==='regular'&&cfg.type!=='change'?cfg.from:rows.map(r=>r.date).sort()[0],to:cfg.group==='regular'&&cfg.type!=='change'?cfg.to:rows.map(r=>r.date).sort().at(-1),place:cfg.group==='regular'?cfg.place:[...new Set(rows.map(where))].join(', '),rowIds:rows.map(r=>r.id),imageIds:cfg.group==='issue'?rows.map(r=>r.id):cfg.repIds.slice(0,5),sections:buildSections(cfg.type,rows),approval:{writer:auth()?.name||'관리자',review:'',approve:''},status:'초안',createdAt:now(),target:cfg.target};renderReportDoc()}
  function reportMetrics(d){const rows=d.rowIds.map(id=>records.find(r=>r.id===id)).filter(Boolean),c=counts(rows),rate=c.total?c.ng/c.total*100:0;return `<div class="mvp3-metrics"><div class="mvp3-metric"><span>전체</span><strong>${c.total}건</strong></div><div class="mvp3-metric"><span>정상</span><strong style="color:var(--ok-text)">${c.ok}건</strong></div><div class="mvp3-metric"><span>결함</span><strong style="color:var(--ng-text)">${c.ng}건</strong></div><div class="mvp3-metric"><span>결함률</span><strong>${rate.toFixed(1)}%</strong></div></div>`}
  function evidenceHtml(sec){const ks=relevantKnowledge(sec.evidence.map(id=>records.find(r=>r.id===id)).filter(Boolean));return `<details class="mvp3-evidence"><summary>근거 ${sec.evidence.length+ks.length}건 보기</summary><div class="mvp3-evidence-body">${sec.evidence.map(id=>{const r=records.find(x=>x.id===id);return r?`<div class="mvp3-evidence-row"><span>작업 기록</span><strong>${esc(r.id)} · ${esc(where(r))}</strong><button class="mvp3-btn" data-r-open="${esc(r.id)}">상세보기</button></div>`:''}).join('')}${ks.map(k=>`<div class="mvp3-evidence-row"><span>현장 지식</span><strong>${esc(k.title)}</strong></div>`).join('')||(!sec.evidence.length?'<div class="mvp3-muted">연결된 근거 기록이 없습니다.</div>':'')}</div></details>`}
  function imageSection(d){if(!d.imageIds?.length)return d.group==='regular'?`<div class="mvp3-image-block"><div class="mvp3-section-title"><h3>대표 불량 사례</h3><button class="mvp3-btn" id="mvp3-doc-pick-rep">사례 선택</button></div><p class="mvp3-muted">선택된 대표 불량 사례가 없습니다. 필요하면 최대 5건을 추가할 수 있습니다.</p></div>`:'';return `<div class="mvp3-image-block"><div class="mvp3-section-title"><h3>${d.group==='regular'?'대표 불량 사례':'첨부 이미지'}</h3>${d.group==='regular'?'<button class="mvp3-btn" id="mvp3-doc-pick-rep">사례 변경</button>':''}</div><div class="mvp3-image-grid">${d.imageIds.map(id=>{const r=records.find(x=>x.id===id);if(!r)return'';return `<div class="mvp3-image-card">${imageBox(r)}<button class="mvp3-remove-image" data-r-remove="${esc(id)}" title="보고서에서만 제외">×</button><div class="mvp3-image-meta"><strong>${esc(r.id)} · ${esc(where(r))}</strong>${esc(stateText(r)+' · '+recordDefects(r).join(', '))}</div></div>`}).join('')}</div></div>`}
  function renderReportDoc(){const box=q('mvp3-report-doc');if(!draft){box.innerHTML='<div class="mvp3-empty"><strong style="display:block;color:var(--ink);font-size:17px;margin-bottom:8px">아직 생성된 초안이 없습니다.</strong>위에서 작성 조건을 정하고 <b>AI 초안 생성</b>을 눌러 주세요.</div>';return}box.innerHTML=`<div class="mvp3-doc-head"><div><h2>${esc(draft.title)}</h2><p>${esc(draft.id)} · ${esc(draft.from)} — ${esc(draft.to)} · ${esc(draft.place||'전체')}</p><p>${esc(draft.purpose)}</p></div><span class="mvp3-status">${esc(draft.status)} · AI 초안</span></div><table class="mvp3-approval"><tr><th>작성</th><th>검토</th><th>승인</th></tr><tr><td>${esc(draft.approval.writer)}</td><td><input id="mvp3-r-review" value="${esc(draft.approval.review)}" placeholder="검토자"></td><td><input id="mvp3-r-approve" value="${esc(draft.approval.approve)}" placeholder="승인자"></td></tr></table>${reportMetrics(draft)}${draft.sections.map((s,i)=>`<section class="mvp3-doc-section" data-r-section="${i}"><div class="mvp3-doc-section-head"><h3>${esc(s.title)}</h3><button class="mvp3-btn mvp3-edit" data-r-edit="${i}">수정</button></div><div class="mvp3-section-text">${esc(s.text)}</div>${s.table||''}<div class="mvp3-section-editor"><textarea rows="6">${esc(s.text)}</textarea><div class="mvp3-inline-actions"><button class="mvp3-btn" data-r-cancel="${i}">취소</button><button class="mvp3-btn primary" data-r-save="${i}">저장</button></div></div>${evidenceHtml(s)}</section>`).join('')}${imageSection(draft)}<div class="mvp3-doc-actions"><span class="mvp3-muted" style="margin-right:auto">섹션별 수정 내용은 현재 초안에 반영됩니다.</span><button class="mvp3-btn" id="mvp3-r-save-draft">초안 저장</button><button class="mvp3-btn" id="mvp3-r-preview">PDF 미리보기</button><button class="mvp3-btn" id="mvp3-r-print">인쇄</button><button class="mvp3-btn" id="mvp3-r-pdf">PDF 저장</button><button class="mvp3-btn primary" id="mvp3-r-confirm">확정</button></div>`;q('mvp3-r-review').oninput=e=>draft.approval.review=e.target.value;q('mvp3-r-approve').oninput=e=>draft.approval.approve=e.target.value;box.onclick=e=>{const edit=e.target.closest('[data-r-edit]'),save=e.target.closest('[data-r-save]'),cancel=e.target.closest('[data-r-cancel]'),remove=e.target.closest('[data-r-remove]'),open=e.target.closest('[data-r-open]');if(edit)box.querySelector(`[data-r-section="${edit.dataset.rEdit}"]`).classList.add('editing');if(cancel){const sec=box.querySelector(`[data-r-section="${cancel.dataset.rCancel}"]`);sec.querySelector('textarea').value=draft.sections[+cancel.dataset.rCancel].text;sec.classList.remove('editing')}if(save){const i=+save.dataset.rSave,sec=box.querySelector(`[data-r-section="${i}"]`);draft.sections[i].text=sec.querySelector('textarea').value;sec.classList.remove('editing');sec.querySelector('.mvp3-section-text').textContent=draft.sections[i].text}if(remove){draft.imageIds=draft.imageIds.filter(id=>id!==remove.dataset.rRemove);cfg.repIds=cfg.repIds.filter(id=>id!==remove.dataset.rRemove);renderReportConfig();renderReportDoc()}if(open)openRecord(open.dataset.rOpen)};q('mvp3-doc-pick-rep')?.addEventListener('click',()=>openPicker('representative'));q('mvp3-r-save-draft').onclick=()=>saveReport(false);q('mvp3-r-confirm').onclick=()=>saveReport(true);q('mvp3-r-preview').onclick=showPreview;q('mvp3-r-print').onclick=()=>printReport(false);q('mvp3-r-pdf').onclick=()=>printReport(true)}
  function saveReport(confirm){if(!draft)return;draft.status=confirm?'확정':'초안';const item=clone(draft);reportHistory=[item,...reportHistory.filter(x=>x.id!==item.id)].slice(0,30);persist(RKEY,reportHistory);renderReportHistory();renderReportDoc();window.FxToast.show(confirm?'보고서를 확정했습니다.':'초안을 저장했습니다.')}
  function renderReportHistory(){q('mvp3-report-history-count').textContent=reportHistory.length+'건';q('mvp3-report-history').innerHTML=reportHistory.length?reportHistory.map(r=>`<button class="mvp3-history-item" data-r-history="${esc(r.id)}"><strong>${esc(r.title)} · ${esc(r.status)}</strong><span>${esc(r.id)}<br>${esc(r.from)} — ${esc(r.to)} · ${esc(r.createdAt)}</span></button>`).join(''):'<div class="mvp3-muted">저장된 보고서가 없습니다.</div>'}
  q('mvp3-report-history').onclick=e=>{const b=e.target.closest('[data-r-history]');if(!b)return;const r=reportHistory.find(x=>x.id===b.dataset.rHistory);if(r){draft=clone(r);cfg.group=draft.group;cfg.type=draft.type;cfg.purpose=draft.purpose;if(draft.group==='regular'){cfg.from=draft.from;cfg.to=draft.to;cfg.place=draft.place}else{cfg.from=defaultFrom;cfg.to=maxDate;cfg.place='전체'}cfg.issueIds=draft.group==='issue'?draft.rowIds.slice():[];cfg.repIds=draft.group==='regular'?draft.imageIds.slice():[];renderReportConfig();renderReportDoc()}}
  function printableHtml(d){const temp=document.createElement('div');temp.className='mvp3-print-sheet';temp.innerHTML=`<h1 style="font-size:24px">${esc(d.title)}</h1><p>${esc(d.id)} · ${esc(d.from)} — ${esc(d.to)} · ${esc(d.place)}</p><table class="mvp3-print-approval" style="width:100%;table-layout:fixed;border-collapse:collapse;margin:18px 0"><tr><th style="border:1px solid #888;padding:8px;text-align:center;background:#f2f2f2;width:33.333%">작성</th><th style="border:1px solid #888;padding:8px;text-align:center;background:#f2f2f2;width:33.333%">검토</th><th style="border:1px solid #888;padding:8px;text-align:center;background:#f2f2f2;width:33.333%">승인</th></tr><tr><td style="border:1px solid #888;padding:8px;text-align:center">${esc(d.approval.writer)}</td><td style="border:1px solid #888;padding:8px;text-align:center">${esc(d.approval.review||'')}</td><td style="border:1px solid #888;padding:8px;text-align:center">${esc(d.approval.approve||'')}</td></tr></table>${d.sections.map(s=>`<section style="border-top:1px solid #bbb;padding:16px 0"><h2 style="font-size:16px">${esc(s.title)}</h2><p style="white-space:pre-wrap;line-height:1.7">${esc(s.text)}</p></section>`).join('')}${d.imageIds?.length?`<section style="border-top:1px solid #bbb;padding-top:16px"><h2 style="font-size:16px">첨부 이미지</h2>${d.imageIds.map(id=>`<div style="display:inline-block;width:30%;margin:1%;vertical-align:top;border:1px solid #bbb;padding:10px"><div style="height:120px;background:#eee;display:flex;align-items:center;justify-content:center">${esc(id)} 용접 이미지</div><p>${esc(id)}</p></div>`).join('')}</section>`:''}`;return temp.innerHTML}
  function showPreview(){if(!draft)return;q('mvp3-preview-body').innerHTML=`<div class="mvp3-print-sheet">${printableHtml(draft)}</div>`;preview.showModal()}
  function printReport(pdf){if(!draft)return;const w=window.open('','_blank','width=980,height=900');if(!w){window.FxToast.show('팝업이 차단되었습니다. 브라우저의 팝업 허용을 확인해 주세요.');return}w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${esc(draft.title)}</title><style>@page{size:A4;margin:16mm}body{font-family:Arial,'Malgun Gothic',sans-serif;color:#111;font-size:12px}h1{margin:0 0 8px}button{display:none}</style></head><body>${printableHtml(draft)}${pdf?'<p style="margin-top:20px;color:#666">PDF 저장: 인쇄 대화상자에서 대상 프린터를 PDF 저장으로 선택하세요.</p>':''}<script>window.onload=()=>setTimeout(()=>window.print(),150)<\/script></body></html>`);w.document.close()}
  function showReports(){if(!admin())return;hideBase();viewKnowledge.classList.remove('is-on');viewReports.classList.add('is-on');document.body.classList.add('mvp3-view-active');navActive('navReports');renderReportConfig();renderReportHistory();renderReportDoc();window.scrollTo(0,0)}
  q('navReports')?.addEventListener('click',showReports);

  // ---------- 작업 선택 팝업 ----------
  function openPicker(mode){pickerMode=mode;pickerSet=new Set(mode==='issue'?cfg.issueIds:cfg.repIds);q('mvp3-picker-title').textContent=mode==='issue'?'보고서 대상 용접건 선택':'대표 불량 사례 선택';q('mvp3-p-from').value=mode==='issue'?minDate:cfg.from;q('mvp3-p-to').value=mode==='issue'?maxDate:cfg.to;q('mvp3-p-place').innerHTML=places().map(p=>`<option>${esc(p)}</option>`).join('');q('mvp3-p-defect').innerHTML='<option value="all">전체</option>'+defects.map(d=>`<option value="${esc(d)}">${esc(d)}</option>`).join('');q('mvp3-p-state').value='all';q('mvp3-p-id').value='';renderPickerRows();picker.showModal()}
  function pickerRows(){const from=q('mvp3-p-from').value,to=q('mvp3-p-to').value,place=q('mvp3-p-place').value,def=q('mvp3-p-defect').value,st=q('mvp3-p-state').value,id=q('mvp3-p-id').value.trim().toUpperCase();return records.filter(r=>r.model!=='ok'&&(!from||r.date>=from)&&(!to||r.date<=to)&&(place==='전체'||where(r)===place)&&(def==='all'||Number(r.p?.[def]||0)>=80)&&(st==='all'||r.st===st)&&(!id||r.id.includes(id))).sort((a,b)=>(b.date+b.time).localeCompare(a.date+a.time))}
  function renderPickerRows(){const rows=pickerRows();q('mvp3-p-rows').innerHTML=rows.map(r=>`<tr><td><input type="checkbox" data-p-id="${esc(r.id)}"${pickerSet.has(r.id)?' checked':''}></td><td class="mono">${esc(r.id)}</td><td>${esc(r.date+' '+r.time)}</td><td>${esc(where(r))}</td><td>${esc(stateText(r))}</td><td>${esc(recordDefects(r).join(', '))}</td><td>${esc(r.memo?'기록 있음':'미기록')}</td></tr>`).join('')||'<tr><td colspan="7" style="text-align:center;color:var(--muted);padding:30px">조건에 맞는 작업이 없습니다.</td></tr>';q('mvp3-p-count').textContent=`검색 ${rows.length}건 · 선택 ${pickerSet.size}건${pickerMode==='representative'?' / 최대 5건':''}`}
  ['mvp3-p-from','mvp3-p-to','mvp3-p-place','mvp3-p-defect','mvp3-p-state','mvp3-p-id'].forEach(id=>q(id).addEventListener(id==='mvp3-p-id'?'input':'change',renderPickerRows));q('mvp3-p-rows').onclick=e=>{const c=e.target.closest('[data-p-id]');if(!c)return;if(c.checked){if(pickerMode==='representative'&&pickerSet.size>=5){c.checked=false;window.FxToast.show('대표 불량 사례는 최대 5건까지 선택할 수 있습니다.');return}pickerSet.add(c.dataset.pId)}else pickerSet.delete(c.dataset.pId);q('mvp3-p-count').textContent=`검색 ${pickerRows().length}건 · 선택 ${pickerSet.size}건${pickerMode==='representative'?' / 최대 5건':''}`};q('mvp3-p-apply').onclick=()=>{if(pickerMode==='issue')cfg.issueIds=[...pickerSet];else{cfg.repIds=[...pickerSet];if(draft?.group==='regular')draft.imageIds=cfg.repIds.slice()}picker.close();renderReportConfig();if(draft)renderReportDoc()};

  // 인증 상태에 따라 관리자 보고서를 감춘다. 현장 지식은 모든 작업자가 사용한다.
  function onAuth(){if(q('navReports'))q('navReports').style.display=admin()?'':'none';if(!admin()&&viewReports.classList.contains('is-on')){hideCustom();window.prototypeHome?.()}renderKList();renderReportHistory()}
  (window.AUTH_HOOKS=window.AUTH_HOOKS||[]).push(onAuth);onAuth();
})();

;
(()=>{
'use strict';
const $=id=>document.getElementById(id), KEY='wd82_mentor_v3', LOCK='wd82-mentor-write';
const labels={ok:'정상',ng:'결함',hold:'추가 검사 필요'};
const state=v=>v==='정상'?'ok':v==='결함'?'ng':'hold';
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const stamp=()=>new Date().toLocaleString('sv-SE',{timeZone:'Asia/Seoul'});
const user=()=>window.AUTH_USER, who=()=>user()?user().no+' '+user().name:'미로그인';
const canOperate=()=>user()?.role==='admin'&&user()?.no==='20150031';
const allowed=r=>!!user()&&(user().role==='admin'||window.inScope(r));
const current=()=>RECORDS.find(r=>r.id===$('hId').textContent.trim());
const clone=v=>JSON.parse(JSON.stringify(v));
let storeError='',busy=false,formId='',formVersion=0,tab='calls',failNext=false,conflictPrefix='j',reviewedVersion=0;
function read(){const raw=localStorage.getItem(KEY);if(!raw)return {records:{},audit:[]};const v=JSON.parse(raw);if(!v||!v.records||!Array.isArray(v.audit))throw Error('저장 데이터 형식을 확인할 수 없습니다.');return v;}
function event(type,id,result,detail={}){return {id:crypto.randomUUID(),type,work:id||'',user:who(),at:stamp(),result,detail};}
async function locked(fn){if(!navigator.locks)throw Error('이 환경에서는 동시 저장 잠금을 지원하지 않습니다. 지원되는 브라우저에서 열어 주세요.');return navigator.locks.request(LOCK,fn);}
async function log(type,id,result,detail={}){try{await locked(()=>{const db=read();db.audit.push(event(type,id,result,detail));localStorage.setItem(KEY,JSON.stringify(db));});}catch(e){storeError='사용 기록 저장 실패: '+e.message;}}
function apply(db){Object.entries(db.records).forEach(([id,v])=>{let r=RECORDS.find(r=>r.id===id);if(!r&&v.base){r=clone(v.base);RECORDS.unshift(r);}if(!r)return;const {memo,st,callAdmin,confirmed,version}=v;Object.assign(r,{memo,st,callAdmin,confirmed,version});});}
try{apply(read());}catch(e){storeError=e.message;}
function msg(text){window.FxToast?.show(text);$('mentor-message').textContent=text;$('mentor-message').parentElement.hidden=!text;if($('mentor-d-message'))$('mentor-d-message').textContent=text;}
const final=document.createElement('section');final.className='mentor-panel';final.id='mentor-final';$('judgePanel').before(final);
const status=document.createElement('div');status.className='mentor-panel';status.hidden=true;status.innerHTML='<div id="mentor-message" class="mentor-message" role="status" aria-live="polite"></div><button type="button" id="mentor-latest" hidden>최신 기록과 내 입력 비교</button>';$('judgePanel').after(status);
function ensureReasons(){for(const prefix of ['j','d']){const area=$(prefix==='j'?'jMemo':'dMemoTa');if(!area||$('mentor-'+prefix+'-reason'))continue;const wrap=document.createElement('label');wrap.className='mentor-reason';wrap.innerHTML='판정 변경 사유 <small class="mentor-muted">AI와 다르게 판정하거나 기존 판정을 변경할 때 입력</small><textarea id="mentor-'+prefix+'-reason" maxlength="500" placeholder="확인한 근거와 판정을 바꾼 이유를 입력하세요."></textarea>';area.parentElement.append(wrap);$('mentor-'+prefix+'-reason').value=current()?.memo?.reason||'';}}
ensureReasons();
const dStatus=document.createElement('div');dStatus.id='mentor-d-message';dStatus.className='mentor-message';dStatus.setAttribute('role','status');$('dMemo').after(dStatus);
const calls=document.createElement('section');calls.className='mentor-panel';calls.id='mentor-call';status.after(calls);
const audit=document.createElement('details');audit.className='mentor-panel';audit.id='mentor-audit';audit.innerHTML='<summary>판정·조치 변경 이력</summary><div class="mentor-table-wrap" id="mentor-work-history"></div>';calls.after(audit);
const dialog=document.createElement('dialog');dialog.id='mentor-conflict';dialog.innerHTML='<h2>다른 사용자가 먼저 저장했습니다</h2><p id="mentor-comparison"></p><p>내 입력은 유지됩니다. 최신 기록을 확인한 뒤 다시 저장 여부를 결정하세요.</p><div class="mentor-actions"><button id="mentor-keep">입력 유지하고 닫기</button><button id="mentor-rebase">최신 기록을 확인했음</button></div>';document.body.append(dialog);
$('mentor-keep').onclick=()=>dialog.close();$('mentor-rebase').onclick=()=>{formVersion=reviewedVersion;dialog.close();msg('확인한 최신 기록을 기준으로 다시 검토한 뒤 저장해 주세요.');};
$('mentor-latest').onclick=()=>{try{const v=read().records[current().id];reviewedVersion=v?.version||0;const area=$(conflictPrefix==='d'?'dMemoTa':'jMemo');$('mentor-comparison').textContent='최신 판정: '+(v?.memo?.judge||'미판정')+'\n최신 조치: '+(v?.memo?.text||'없음')+'\n작성자: '+(v?.memo?.by||'-')+'\n\n내 조치 입력: '+(area?.value||'')+'\n내 변경 사유: '+($('mentor-'+conflictPrefix+'-reason')?.value||'');dialog.showModal();}catch(e){msg(e.message);}};
function paint(r){if(!r||!user())return;ensureReasons();
 if(formId!==r.id){formId=r.id;formVersion=r.version||0;['j','d'].forEach(p=>{if($('mentor-'+p+'-reason'))$('mentor-'+p+'-reason').value=r.memo?.reason||'';});msg(storeError);$('mentor-latest').hidden=true;log('화면 조회',r.id,'성공',{screen:'분석 결과'});}
 const ai=labels[r.model]||r.model,m=r.memo;
 final.innerHTML='<h2>작업자 최종 판정</h2><p>AI 분석: <strong>'+esc(ai)+'</strong>　 /　최종 판정: <strong>'+esc(m?.judge||'작업자 미판정')+'</strong></p>'+(m?'<p>변경 사유: '+esc(m.reason||'기존 기록 · 변경 사유 미기록')+'</p><p>실제 조치: '+esc(m.text)+'</p><small>'+esc(m.by)+' · '+esc(m.at)+'</small>':'<p class="mentor-muted">AI 확률과 기준 초과 개수는 최종 판정 저장 후에도 유지됩니다.</p>');
 $('mentor-j-reason').disabled=$('judgePanel').classList.contains('ro');
 paintCall(r);paintHistory(r);if($('viewOperations')?.classList.contains('is-on'))renderOps();
}
function paintCall(r){const c=r.callAdmin,stages=[['요청',c&&{by:c.by,at:c.at}],['확인',c?.acknowledged],['완료',c?.completed]];
 const badge=c?(c.completed?'<span class="mc-badge">처리 완료</span>':'<span class="mc-badge wait">'+(c.acknowledged?'확인됨':'요청됨')+'</span>'):'';
 calls.innerHTML='<div class="mc-head"><h2>관리자 호출</h2>'+badge+'</div>'+(c?'<div class="mc-tl">'+stages.map(([name,v],i)=>'<div class="mc-st'+(v?' done':'')+(i===2?' last':'')+'"><div class="mc-dot">'+(v&&i===2?'✓':'')+'</div><strong>'+name+'</strong><small>'+(v?esc(v.by+' · '+String(v.at||'').slice(0,16)):'대기')+'</small></div>').join('')+'</div>':'<p class="mentor-muted" style="margin:14px 0 0">아직 관리자 호출이 없습니다.</p>')+'<div class="mentor-actions">'+(!c&&user()?.role==='worker'?'<button data-mentor-call="request" data-work="'+esc(r.id)+'">관리자 호출</button>':'')+(c&&!c.completed&&user()?.role==='admin'?'<button data-mentor-call="'+(c.acknowledged?'complete':'ack')+'" data-work="'+esc(r.id)+'">'+(c.acknowledged?'처리 완료':'호출 확인')+'</button>':'')+'</div><div class="mc-note"><span class="mc-i">i</span>조치 기록 완료와 관리자 호출 완료는 별도로 관리됩니다.</div>';
 if(c)$('hCall').innerHTML='<span>관리자 호출 · '+(c.completed?'처리 완료':c.acknowledged?'확인됨':'요청됨')+'</span>';
}
function table(heads,rows){return '<div class="mentor-table-wrap"><table class="mentor-table"><thead><tr>'+heads.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+(rows.length?rows.map(row=>'<tr>'+row.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join(''):'<tr><td colspan="'+heads.length+'">기록이 없습니다.</td></tr>')+'</tbody></table></div>';}
function paintHistory(r){try{const a=read().audit.filter(e=>e.work===r.id&&e.type==='판정 저장 완료').reverse();$('mentor-work-history').innerHTML=table(['시각 / 판정자','변경 전 → 후','사유 / 조치'],a.map(e=>[esc(e.at)+'<br>'+esc(e.user),esc(e.detail.before||'미판정')+' → '+esc(e.detail.after),esc(e.detail.reason||'동일 판정')+'<br>'+esc(e.detail.action)]));}catch(e){$('mentor-work-history').textContent=e.message;}}
async function save(r,chosen,text,prefix){if(busy||!allowed(r))return false;if(Array.from(text.trim()).length<10){msg('10글자 이상 작성해 주세요.');$(prefix==='d'?'dMemoTa':'jMemo').focus();return false;}const reason=$('mentor-'+prefix+'-reason').value.trim();if((state(chosen)!==r.model||(r.memo&&r.memo.judge!==chosen))&&!reason){msg('판정 변경 사유를 입력해 주세요.');$('mentor-'+prefix+'-reason').focus();return false;}
 busy=true;document.body.setAttribute('aria-busy','true');msg('저장 중…');await log('저장 시도',r.id,'시도');if(environment.api){try{await environment.api.saveAction(r,chosen,text,reason);}catch(e){msg('저장에 실패하였습니다. '+e.message);await log('판정 저장 실패',r.id,'실패',{message:e.message});busy=false;document.body.removeAttribute('aria-busy');return false;}}
 try{const saved=await locked(()=>{const db=read(),prev=db.records[r.id],version=prev?.version||0;if(version!==formVersion){const e=Error('다른 사용자가 먼저 저장했습니다. 내 입력을 유지했습니다.');e.conflict=true;throw e;}if(failNext){failNext=false;throw Error('저장 실패 시연입니다. 입력은 유지됩니다. 다시 저장해 주세요.');}
 const value={base:prev?.base||clone(r),memo:{judge:chosen,text:text.trim()||'(메모 없음)',reason,by:who(),at:stamp()},st:state(chosen),callAdmin:prev?.callAdmin||r.callAdmin||null,confirmed:r.confirmed||null,version:version+1};db.records[r.id]=value;db.audit.push(event('판정 저장 완료',r.id,'성공',{before:prev?.memo?.judge||r.memo?.judge||null,after:chosen,reason,action:value.memo.text}));localStorage.setItem(KEY,JSON.stringify(db));return value;});
 Object.assign(r,saved);formVersion=saved.version;msg('저장되었습니다');$('mentor-latest').hidden=true;return true;
 }catch(e){conflictPrefix=prefix;msg('저장에 실패하였습니다. '+e.message);if(e.conflict){$('mentor-latest').hidden=false;if(prefix==='d')$('mentor-latest').click();}await log('판정 저장 실패',r.id,'실패',{message:e.message});return false;}finally{busy=false;document.body.removeAttribute('aria-busy');}}
async function callAction(id,action){const r=RECORDS.find(r=>r.id===id);if(!r||!allowed(r))return;if(action==='request'&&user().role!=='worker'||action!=='request'&&user().role!=='admin')return;
 try{if(environment.api)await environment.api.callAction(r,action);await locked(()=>{const db=read(),prev=db.records[id]||{base:clone(r),memo:r.memo,st:r.st,confirmed:r.confirmed||null,version:0},c=clone(prev.callAdmin||r.callAdmin||null);let next=c;
 if(action==='request'){if(c)return;next={by:who(),at:stamp()};}else {if(!c)throw Error('호출 요청이 없습니다.');if(action==='ack'){if(c.acknowledged||c.completed)return;c.acknowledged={by:who(),at:stamp()};}else{if(!c.acknowledged)throw Error('호출을 먼저 확인해 주세요.');if(c.completed)return;c.completed={by:who(),at:stamp()};}}
 db.records[id]={...prev,callAdmin:next};db.audit.push(event('관리자 호출 '+({request:'요청',ack:'확인',complete:'완료'}[action]),id,'성공'));localStorage.setItem(KEY,JSON.stringify(db));r.callAdmin=next;});
 if(current()?.id===r.id)paintCall(r);window.dispatchEvent(new Event('prototype-admin-call'));window.renderAdminCallNotifications?.();renderOps();msg('호출 상태를 저장했습니다.');
 }catch(e){msg(e.message);await log('호출 저장 실패',id,'실패',{message:e.message});}}
window.Mentor={save,paint,feedback:msg,beforeGo(){try{apply(read());formId='';}catch(e){storeError=e.message;}}};
const nav=document.createElement('div');nav.id='navOperations';nav.className='navitem';nav.textContent='운영 관리';nav.tabIndex=0;nav.setAttribute('role','button');document.querySelector('.topnav').append(nav);
const view=document.createElement('section');view.id='viewOperations';view.className='mvp3-view';view.innerHTML='<h1>운영 관리</h1><p class="mentor-muted">로컬 시연 · 이 브라우저에 저장됩니다. 서버 저장·외부 푸시·서버 권한 검증은 연결 전입니다.</p><div class="mentor-tabs" id="mentor-tabs"></div><div id="mentor-ops-content"></div><details class="mentor-panel"><summary>검증 도구와 시연 범위</summary><p>같은 브라우저에서 이 파일을 두 탭으로 열어 작업자와 관리자로 각각 로그인할 수 있습니다. 저장 후 새로고침, 호출 상태 공유, 같은 기록의 충돌을 확인하세요.</p><button type="button" id="mentor-fail">다음 판정 저장 1회 실패시키기</button><p id="mentor-test-status"></p><p>동시 저장은 브라우저 잠금으로 보호합니다. 별도 기기·서버 사이의 동시 수정 검증은 포함하지 않습니다. 운영 권한은 지정 관리자 20150031의 화면 시연용 권한입니다.</p></details>';document.querySelector('.workspace').append(view);
nav.onclick=()=>{if(!canOperate())return;['viewResult','viewHistory','viewDashboard','ovWorkers'].forEach(id=>$(id).style.display='none');['viewKnowledge','viewReports'].forEach(id=>$(id).classList.remove('is-on'));document.querySelectorAll('.topnav .navitem').forEach(e=>e.setAttribute('aria-current','false'));nav.setAttribute('aria-current','page');view.classList.add('is-on');document.body.classList.add('mvp3-view-active');renderOps();log('화면 조회','','성공',{screen:'운영 관리'});window.scrollTo(0,0);};nav.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();nav.click();}};
$('mentor-fail').onclick=()=>{failNext=true;$('mentor-test-status').textContent='이 탭의 다음 판정 저장 1회가 실패합니다.';};
function renderOps(){if(!canOperate())return;const names={calls:'미처리 호출',history:'판정 변경 이력',errors:'저장·API 오류',events:'사용 기록',duty:'대응 담당·알림 범위'};$('mentor-tabs').innerHTML=Object.entries(names).map(([key,n])=>'<button data-ops-tab="'+key+'" aria-pressed="'+(key===tab)+'">'+n+'</button>').join('');let db;try{db=read();}catch(e){$('mentor-ops-content').textContent=e.message;return;}let html='';

 if(tab==='calls')html=table(['작업 / 공정','요청자 / 시각','경과','상태','처리'],RECORDS.filter(r=>r.callAdmin&&!r.callAdmin.completed).map(r=>{const c=r.callAdmin;const mins=Math.max(0,Math.floor((Date.now()-new Date(c.at.replace(' ','T')+'+09:00').getTime())/60000));return ['<button data-ops-open="'+esc(r.id)+'">'+esc(r.id)+'</button><br>'+esc(r.line+' '+r.proc+'공정'),esc(c.by)+'<br>'+esc(c.at),Number.isFinite(mins)?(mins<60?mins+'분':mins<1440?Math.floor(mins/60)+'시간':Math.floor(mins/1440)+'일'):'시각 확인 필요',c.acknowledged?'확인됨':'요청됨','<button data-mentor-call="'+(c.acknowledged?'complete':'ack')+'" data-work="'+esc(r.id)+'">'+(c.acknowledged?'처리 완료':'확인')+'</button>'];}));
 if(tab==='duty')html='<p class="mentor-muted">계정·권한은 근무자 관리에서, 호출 확인·완료는 미처리 호출 탭·알림 종·작업물 화면에서 처리합니다.</p>'+table(['항목','내용'],[['호출·저장 오류 1차 대응','관리자 ('+esc(AUTH_SEED.filter(u=>u.role==='admin').map(u=>u.name+' '+u.no).join(', '))+')'],['서버·API 장애','백엔드 담당'],['모델 판정 이상','AI 담당'],['알림 — 이 화면 보는 중','알림 배지 + 알림음'],['알림 — 다른 탭·창 보는 중','알림음'],['알림 — 브라우저 닫힘','알림 없음 · 웹푸시는 서버 연결 후'],['알림 받는 사람','관리자만']])+'<p class="mentor-muted">대응 담당은 시연용 가정입니다 — 팀 확정 필요.</p>';
 if(tab==='errors')html='<p class="mentor-muted">현재 수집 대상은 로컬 저장 오류입니다. 실제 API 오류는 서버 연결 후 수집해야 합니다.</p>'+eventsTable(db.audit.filter(e=>e.result==='실패'));
 if(tab==='history')html=table(['시각 / 사용자','작업','변경 전 → 후','사유 / 조치'],db.audit.filter(e=>e.type==='판정 저장 완료').reverse().map(e=>[esc(e.at)+'<br>'+esc(e.user),esc(e.work),esc(e.detail.before||'미판정')+' → '+esc(e.detail.after),esc(e.detail.reason||'동일 판정')+'<br>'+esc(e.detail.action)]));
 if(tab==='events')html=eventsTable(db.audit);$('mentor-ops-content').innerHTML=html;
}
function eventsTable(rows){return table(['시각','사용자 / 작업','이벤트','결과','내용'],rows.slice().reverse().map(e=>[esc(e.at),esc(e.user)+'<br>'+esc(e.work),esc(e.type),esc(e.result),'<div class="mentor-details">'+esc(Object.entries(e.detail||{}).map(([k,v])=>k+': '+v).join('\n'))+'</div>']));}
window.addEventListener('click',e=>{const t=e.target.closest?.('[data-mentor-call],[data-act="call"],[data-ack-call],[data-complete-call]');if(t){e.preventDefault();e.stopImmediatePropagation();const action=t.dataset.mentorCall||(t.hasAttribute('data-ack-call')?'ack':t.hasAttribute('data-complete-call')?'complete':'request');callAction(t.dataset.work||t.dataset.ackCall||t.dataset.completeCall||current()?.id,action);return;}
 const op=e.target.closest?.('[data-ops-tab]');if(op){tab=op.dataset.opsTab;renderOps();}const link=e.target.closest?.('[data-ops-open]');if(link)window.prototypeAdminOpen(link.dataset.opsOpen);if(e.target.closest?.('#mentor-workers'))$('navWorkers').click();
 if(e.target.closest?.('[data-act="judge"]'))queueMicrotask(()=>{$('mentor-j-reason').disabled=false;});
},true);
window.addEventListener('storage',e=>{if(e.key!==KEY)return;try{const db=read(),r=current(),latest=db.records[r?.id];if(latest&&(latest.version||0)!==formVersion&&formId===r?.id){msg('다른 탭에서 이 작업을 수정했습니다. 현재 입력은 유지됩니다.');$('mentor-latest').hidden=false;}RECORDS.forEach(x=>{if(db.records[x.id])x.callAdmin=db.records[x.id].callAdmin;});paintCall(current());window.dispatchEvent(new Event('prototype-admin-call'));renderOps();}catch(e){msg('공유 기록 읽기 실패: '+e.message);}});
function onAuth(){nav.style.display=canOperate()?'':'none';view.classList.remove('is-on');formId='';try{apply(read());}catch(e){storeError=e.message;}if(user()){window.prototypeGo($('hId').textContent.trim());paint(current());log('로그인','','성공');}}
AUTH_HOOKS.push(onAuth);onAuth();
})();

;

/* Previous-work summary: preserves the original record-date/scope calculation. */
(()=>{
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dlg=document.createElement('dialog');dlg.id='handoffCard';dlg.setAttribute('aria-labelledby','handoffTitle');document.body.append(dlg);
const topName=r=>Object.entries(r.p||{}).sort((a,b)=>b[1]-a[1])[0]?.[0]||'결함';
const place=r=>r.line+' '+r.proc+'공정';
function show(fresh){const u=window.AUTH_USER;if(!fresh||!u||u.role==='admin')return;
const key='wd-handoff-hide-'+u.no,today=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Seoul'});try{if(localStorage.getItem(key)===today)return}catch{}
const all=(window.RECORDS||[]).filter(r=>{const sc=u.scope[r.line[0]];return !!sc&&sc.indexOf(r.proc)>=0});if(!all.length)return;
const last=all.map(r=>r.date).sort().at(-1),shift=all.filter(r=>r.date===last),remain=all.filter(r=>r.model!=='ok'&&!r.memo),calls=all.filter(r=>r.callAdmin&&!r.callAdmin.completed),cnt={};
shift.filter(r=>r.st!=='ok').forEach(r=>{const n=topName(r);cnt[n]=(cnt[n]||0)+1});const rep=Object.entries(cnt).filter(x=>x[1]>=2).sort((a,b)=>b[1]-a[1]);
const notes=all.filter(r=>r.memo&&r.memo.text).sort((a,b)=>(b.date+b.time).localeCompare(a.date+a.time)).slice(0,2);
const scope=Object.entries(u.scope).flatMap(([line,ps])=>ps.map(p=>line+'라인 '+p+'공정')).join(' · ');
dlg.innerHTML='<div class="ho-body"><header class="ho-head"><div><h2 id="handoffTitle">이전 근무 요약</h2><p>'+esc(scope)+'</p><p>마지막 기록일 '+esc(last)+' 기준 · 이어서 확인할 내용을 정리했습니다.</p></div><button type="button" class="ho-close" id="handoffX" aria-label="닫기"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19"/></svg></button></header>'
+'<div class="ho-metrics"><div class="ho-metric"><h3>처리 필요 작업</h3><strong>'+remain.length+'건</strong><p>최종 판정과 조치 기록을 확인할 작업입니다.</p></div><div class="ho-metric"><h3>주요 이슈</h3><strong>'+rep.length+'건</strong><p>마지막 기록일에 2건 이상 반복된 결함 유형입니다.</p></div></div>'
+'<section class="ho-section"><div class="ho-section-head"><h3>처리 필요 작업</h3><span class="ho-count">전체 '+remain.length+'건</span></div><div class="ho-list">'+(remain.length?remain.map(r=>'<div class="ho-row"><div><strong>'+esc(r.id)+' · '+esc(r.model==='hold'?'판단 보류':topName(r))+'</strong><p>'+esc(place(r))+' · '+esc(r.date+' '+r.time)+'</p><p>'+(r.model==='hold'?'최종 판정과 조치 기록을 확인해 주세요.':'결함 판정 후 조치가 기록되지 않았습니다.')+'</p></div><div class="ho-actions"><span class="ho-state '+(r.model==='hold'?'hold':'')+'">'+(r.model==='hold'?'확인 필요':'조치 필요')+'</span><button type="button" class="mvp3-btn" data-handoff-work="'+esc(r.id)+'">작업 보기</button></div></div>').join(''):'<div class="ho-row"><p>처리할 미완료 작업이 없습니다.</p></div>')+'</div></section>'
+'<section class="ho-section"><h3>이전 근무 주요 이슈</h3>'+(rep.length?rep.map(([name,n])=>'<div class="ho-issue"><strong>'+esc(name)+' 반복 발생</strong><p>'+esc(last)+' · 담당 공정에서 '+n+'건 확인</p></div>').join(''):'<p>같은 결함이 2건 이상 반복된 기록이 없습니다.</p>')+'</section>'
+'<section class="ho-section"><h3>관리자 확인·전달 사항</h3><p>미처리 관리자 호출 '+calls.length+'건'+(calls.length?' · '+calls.map(r=>esc(r.id)).join(', '):'')+'</p>'+(notes.length?notes.map(r=>'<p><strong>'+esc(r.id)+'</strong> · '+esc(r.memo.text)+'</p>').join(''):'<p>남겨진 조치 메모가 없습니다.</p>')+'</section></div><footer class="ho-foot"><label><input id="handoffHide" type="checkbox">오늘 하루 다시 보지 않기</label><button type="button" class="mvp3-btn" id="handoffClose">닫기</button></footer>';
const close=()=>dlg.close();dlg.querySelector('#handoffX').onclick=close;dlg.querySelector('#handoffClose').onclick=close;
dlg.onclose=()=>{if(dlg.querySelector('#handoffHide')?.checked)try{localStorage.setItem(key,today)}catch{}};
dlg.querySelectorAll('[data-handoff-work]').forEach(b=>b.onclick=()=>{close();window.prototypeOpen?.(b.dataset.handoffWork)});dlg.showModal();
}
(window.AUTH_HOOKS=window.AUTH_HOOKS||[]).push(show);
})();

;

(()=>{'use strict';
const $=id=>document.getElementById(id);
// Retain all row nodes and existing selection handlers when moving pages.
const pages=new Map();
function paginate(id){const el=$(id);if(!el)return;let state=pages.get(id);if(!state){state={page:1,nodes:[],nav:document.createElement('nav')};state.nav.className='fx-pager';state.nav.setAttribute('aria-label','목록 페이지');pages.set(id,state)}
const nodes=[...el.children].filter(n=>!n.querySelector('[colspan]')&&!n.classList.contains('mvp3-empty')&&!n.classList.contains('mvp3-muted'));
if(nodes.length!==state.nodes.length||nodes.some((n,i)=>n!==state.nodes[i]))state.page=1;
state.nodes=nodes;const count=Math.ceil(nodes.length/10);state.page=Math.min(state.page,Math.max(count,1));nodes.forEach((n,i)=>n.classList.toggle('fx-page-hidden',i<(state.page-1)*10||i>=state.page*10));
const host=el.tagName==='TBODY'?el.closest('table').parentElement:el;host.after(state.nav);state.nav.hidden=count<=1;if(count<=1)return;
state.nav.innerHTML='<span>'+nodes.length+'건 · '+((state.page-1)*10+1)+'–'+Math.min(state.page*10,nodes.length)+'건</span>';
function button(label,p,disabled,current){const b=document.createElement('button');b.type='button';b.textContent=label;b.disabled=disabled;b.setAttribute('aria-label',label==='이전'||label==='다음'?label+' 페이지':p+'페이지');if(current)b.setAttribute('aria-current','page');b.onclick=()=>{state.page=p;paginate(id);state.nav.querySelector('[aria-current=page]')?.focus()};state.nav.append(b)}
button('이전',state.page-1,state.page===1);let last=0;for(let n=1;n<=count;n++){if(n!==1&&n!==count&&Math.abs(n-state.page)>1)continue;if(last&&n-last>1){const t=document.createElement('span');t.textContent='…';state.nav.append(t)}button(String(n),n,false,n===state.page);last=n}button('다음',state.page+1,state.page===count);
}
let pending=false;function update(){pending=false;['rows','mvp3-k-list','mvp3-report-history','mvp3-p-rows'].forEach(paginate);document.querySelectorAll('.mentor-message').forEach(el=>{const t=el.textContent;el.dataset.tone=t.includes('실패')||t.includes('먼저 저장')?'error':t==='저장되었습니다'?'success':t.includes('저장 중')?'loading':'warning'});document.querySelectorAll('img').forEach(img=>{if(img.dataset.fxImage)return;img.dataset.fxImage='1';if(!img.complete){img.classList.add('fx-image-loading');const done=()=>img.classList.remove('fx-image-loading');img.addEventListener('load',done,{once:true});img.addEventListener('error',done,{once:true})}});}
// Observe data rendering only; detach while decorating to avoid feedback loops.
const observer=new MutationObserver(()=>{if(!pending){pending=true;requestAnimationFrame(run)}});function run(){observer.disconnect();update();observer.observe(document.body,{subtree:true,childList:true,characterData:true})}run();
})();

;

(()=>{const el=document.createElement('aside');el.id='fx-toast';el.hidden=true;el.setAttribute('popover','manual');el.innerHTML='<div id="fx-toast-text" role="status" aria-live="polite" aria-atomic="true"></div><button type="button" id="fx-toast-compare" hidden>최신 기록과 내 입력 비교</button><button type="button" id="fx-toast-close" aria-label="알림 닫기"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button>';document.body.append(el);let timer,remaining=0,started=0;
const text=el.querySelector('#fx-toast-text'),compare=el.querySelector('#fx-toast-compare');
function close(){clearTimeout(timer);remaining=0;if(el.matches(':popover-open'))el.hidePopover();el.hidden=true;}
function resume(){clearTimeout(timer);if(remaining>0){started=Date.now();timer=setTimeout(close,remaining)}}function pause(){clearTimeout(timer);if(remaining>0)remaining=Math.max(1,remaining-(Date.now()-started))}
window.FxToast={show(message){if(!message){close();return}clearTimeout(timer);const failed=/실패|다른.*(수정|저장)/.test(message),loading=message.includes('저장 중'),success=/저장되었습니다|저장했습니다/.test(message);const warning=/10글자|입력해|선택해|최대|차단|먼저 선택/.test(message);el.dataset.tone=failed?'error':success?'success':warning?'warning':'info';text.setAttribute('role',failed?'alert':'status');text.setAttribute('aria-live',failed?'assertive':'polite');text.textContent=message;compare.hidden=!/다른.*(수정|저장)/.test(message);el.hidden=false;if(el.showPopover&&!el.matches(':popover-open'))el.showPopover();remaining=2000;resume()},close};
el.querySelector('#fx-toast-close').onclick=close;compare.onclick=()=>document.getElementById('mentor-latest')?.click();
})();

;

(()=>{const d=document.createElement('dialog');d.id='fx-ask';d.setAttribute('aria-labelledby','fx-ask-text');d.innerHTML='<p id="fx-ask-text"></p><small>2초 후 자동으로 닫히며, 입력은 유지됩니다.</small><div class="actions"><button type="button" value="no">취소</button><button type="button" value="yes">확인</button></div>';document.body.append(d);let finish=null,timer;function settle(ok){if(!finish)return;const resolve=finish;finish=null;clearTimeout(timer);d.close();resolve(ok)}d.querySelector('[value=no]').onclick=()=>settle(false);d.querySelector('[value=yes]').onclick=()=>settle(true);d.addEventListener('cancel',e=>{e.preventDefault();settle(false)});window.FxAsk=message=>{if(finish)settle(false);window.FxToast.close();return new Promise(resolve=>{finish=resolve;d.querySelector('p').textContent=message;d.showModal();d.querySelector('[value=no]').focus();timer=setTimeout(()=>settle(false),2000)})};})();

return { window, activate(){window.AUTH_USER=environment.account;window.AUTH_HOOKS.forEach(f=>f(true));window.prototypeStatScope?.()} };
}
