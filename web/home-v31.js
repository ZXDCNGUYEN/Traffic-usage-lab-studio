'use strict';
(()=>{const put=(id,value)=>{const el=document.getElementById(id);if(el)el.textContent=value};
getJson('./api/v3/status').then(d=>{put('home-server','Đang hoạt động');put('home-role',({guest:'Khách',citizen:'Người dùng',research:'Nghiên cứu',traffic:'Quản lý',admin:'Admin'})[d.role]||'—')}).catch(()=>put('home-server','Không kết nối được'));
getJson('./api/status').then(d=>put('home-ai',d.providers?.join(' / ')||'Xử lý cục bộ')).catch(()=>{});
getJson('./api/v3/open').then(d=>put('home-refs',d.data.length)).catch(()=>{});
})();
