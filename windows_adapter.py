"""Windows preview adapter: pure normalized telemetry -> common anonymous card UI."""
import win_telemetry
import win_gpu
from core import *
def cards_from_windows(data,gpu=None):
    cpu=data["cpu"];mem=data["memory"];stale=data["stale"]
    notes="Windows 공급자 보고값. 실제 Windows 실행 미검증."
    cards=[card("CPU",[["논리 코어",cpu["logical_processors"] or NA],["사용률(샘플)",NA if cpu["load_pct"] is None else f"{cpu['load_pct']}%"]],"unknown" if cpu["load_pct"] is None else "ok",cpu["load_pct"],notes,temperature_c=None),
           card("메모리",[["전체",human(mem["total_bytes"])],["여유",human(mem["free_bytes"])]],state_for(mem["used_pct"]),mem["used_pct"],notes,capacity_bytes=mem["total_bytes"],free_bytes=mem["free_bytes"]),
           card("열·전원",[["시스템 열 압박",NA],["전원 정보",NA]],"unknown",note="이 Preview의 지원 범위 외입니다.",temperature_c=None)]
    gpu=gpu or {"status":"unsupported","gpus":[]}
    why={"unsupported":"NVIDIA 도구 미지원 또는 AMD/Intel 미연동","not_verified":"설치 도구 없음 또는 로컬 서명 확인 불가","unavailable":"OS 경로 확인 불가","failed":"조회 실패 또는 시간 초과","ok":"공급자 보고"} .get(gpu.get("status"),NA)
    cards.append(card("CPU 온도",[["CPU 온도",NA],["이유","실제 CPU 패키지 센서 제공자 미연동"]],"unknown",note="ACPI 열 영역은 CPU 패키지 온도와 다를 수 있습니다.",temperature_c=None))
    for n,g in enumerate(gpu.get("gpus",[]),1):
        temp=temperature(g.get("temp_c"));load=decimal(g.get("load_pct"),0,100)
        cards.append(card(f"GPU {n}",[["GPU 온도",temp_text(temp)],["GPU 사용률",NA if load is None else f"{load:g}%"],["제공자","NVIDIA"]],"unknown" if temp is None else "ok",load,"실제 장치 임계값·정상 여부를 단정하지 않습니다.",temperature_c=temp,gpu_temperature=True))
    if not gpu.get("gpus"):
        cards.append(card("GPU 온도",[["GPU 온도",NA],["이유",why]],"unknown",note="드라이버 설치·권한 상승·설정 변경을 자동 수행하지 않습니다.",temperature_c=None,gpu_temperature=True))
    count={"logical":0,"physical":0}
    for row in data["storage"]:
        scope=row["scope"];count[scope]+=1;n=count[scope]
        if scope=="logical":
            kind={"fixed":"로컬 고정 볼륨","removable":"이동식 볼륨"}.get(row["kind"],NA)
            cards.append(card(f"논리 볼륨 {n}",[["분류",kind],["파일시스템",row.get("filesystem") or NA],["전체",human(row["total_bytes"])],["여유",human(row["free_bytes"])],["사용률",NA if row["used_pct"] is None else f"{row['used_pct']:.1f}%"],["센서 온도",NA]],state_for(row["used_pct"]),row["used_pct"],"고정 볼륨은 가상·SAN도 포함될 수 있습니다. 물리 장치와 연결 관계 미확인.",capacity_bytes=row["total_bytes"],free_bytes=row["free_bytes"],temperature_c=None))
        else:
            health={"healthy":"정상(공급자 보고)","warning":"주의(공급자 보고)","unhealthy":"문제(공급자 보고)"}.get(row["health"],NA)
            state={"healthy":"ok","warning":"warn","unhealthy":"bad"}.get(row["health"],"unknown")
            temperature_c=row["temp_c"]
            cards.append(card(f"물리 저장장치 {n}",[["매체",row["kind"].upper() if row["kind"] in ("ssd","hdd","scm") else NA],["연결 방식",row.get("bus") or NA],["용량",human(row["total_bytes"])],["건강 상태",health],["장치 온도",temp_text(temperature_c)]],state,note="권한·장치·USB 브리지 등에서 제공하지 않는 온도는 측정 불가. 볼륨과 일대일 매핑하지 않습니다.",capacity_bytes=row["total_bytes"],temperature_c=temperature_c))
    names={"memory":"메모리","cpu":"CPU","volumes":"논리 볼륨","disks":"물리 저장장치"}
    statuses={"ok":"응답 받음","unsupported":"미지원","error":"조회 실패","missing":"응답 없음"}
    cards.append(card("저장장치 연결 현황",[["논리 볼륨 목록",count["logical"] if data["providers"]["volumes"]=="ok" else NA],["물리 장치 목록",count["physical"] if data["providers"]["disks"]=="ok" else NA]],"ok" if data["providers"]["volumes"]=="ok" and data["providers"]["disks"]=="ok" else "unknown",note="현재 공급자 목록이며 연결 해제나 미지원은 다음 조회에서 빠질 수 있습니다."))
    cards.append(card("조회 상태",[[names[k],statuses.get(v,NA)] for k,v in data["providers"].items()],"unknown" if any(v!="ok" for v in data["providers"].values()) else "ok",note="권한 요청, 반복 실행, 드라이버 설치를 자동으로 하지 않습니다."))
    if stale:
        cards=[{**c,"state":"warn" if c["state"]=="ok" else c["state"],"note":"Windows 측정 시각 불명 또는 오래된 값. "+c["note"]} for c in cards]
    return cards
def collect_windows(_runner=None):
    return cards_from_windows(win_telemetry.collect(timeout=15),win_gpu.collect())
