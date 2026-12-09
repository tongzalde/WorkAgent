import os
import datetime
import ctypes
import win32com.client as win32
import pythoncom
from win32com.shell import shell, shellcon


def get_desktop_dir():
    """어느 직원 PC에서 실행하든 해당 사용자의 바탕화면 경로를 반환"""
    # 윈도우가 관리하는 실제 바탕화면 (OneDrive 및 경로 변경 포함)
    desktop = shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0)
    if not desktop or not os.path.isdir(desktop):
        raise FileNotFoundError("윈도우 바탕화면 폴더를 찾을 수 없습니다.")
    return desktop


# 1. 원본 형식 (19개 열) - 기존 '달성재고' 및 '달성재고(단위 : EA)' 모두 허용
ORIGINAL_BASE = [
    "사업장", "순번", "형번", "길이", "통합색상", "세부색상",
    "후", "아", "랩", "도장", "테잎", "열처리",
    "MEINS", "MEINH", "MTART", "MATKL", "후2", "아2"
]
ORIGINAL_HEADERS_LIST = [
    ORIGINAL_BASE + ["달성재고"],
    ORIGINAL_BASE + ["달성재고(단위 : EA)"]
]

# 2. 알맞게 삭제된 형식 (7개 열) - 기존 '달성재고' 및 '달성재고(단위 : EA)' 모두 허용
CLEANED_BASE = [
    "사업장", "순번", "형번", "길이", "통합색상", "세부색상"
]
CLEANED_HEADERS_LIST = [
    CLEANED_BASE + ["달성재고"],
    CLEANED_BASE + ["달성재고(단위 : EA)"]
]


def show_format_error_popup(message="형식이 다릅니다!"):
    # 0x10: 빨간색 X 에러 아이콘, 0x40000: 항상 최상단(TopMost)에 표시
    ctypes.windll.user32.MessageBoxW(0, message, "엑셀 형식 오류", 0x10 | 0x40000)


def process_inventory_excel(input_path=None, base_dir=None, password="skatjsdkfalsba", col_width=20):
    if not input_path and base_dir:
        for name in ["직매재고.xls", "직매재고.xlsx"]:
            candidate = os.path.join(base_dir, name)
            if os.path.exists(candidate):
                input_path = candidate
                break

    if not input_path or not os.path.exists(input_path):
        raise FileNotFoundError("처리할 '직매재고.xls' 또는 '직매재고.xlsx' 파일을 찾을 수 없습니다.")

    input_path = os.path.abspath(input_path)
    save_dir = get_desktop_dir()

    today_str = datetime.datetime.now().strftime("%y%m%d")
    output_path = os.path.join(save_dir, f"남선알미늄 일일 보유 재고 현황_{today_str}.xlsx")

    pythoncom.CoInitialize()
    excel = win32.gencache.EnsureDispatch("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False
    wb = None
    
    try:
        wb = excel.Workbooks.Open(input_path)
        ws = wb.ActiveSheet

        last_col = ws.UsedRange.Columns.Count

        # 1행 헤더 읽기 (뒤쪽 빈 열이 잡히는 경우를 대비해 오른쪽 끝 공백 제거)
        current_headers = []
        for c in range(1, last_col + 1):
            cell_val = ws.Cells(1, c).Value
            val = str(cell_val).strip() if cell_val is not None else ""
            current_headers.append(val)

        while current_headers and current_headers[-1] == "":
            current_headers.pop()

        is_original = current_headers in ORIGINAL_HEADERS_LIST
        is_cleaned = current_headers in CLEANED_HEADERS_LIST

        # 원본(19열)도 아니고 알맞게 삭제된 형식(7열)도 아니면 경고창 띄우고 중단
        if not is_original and not is_cleaned:
            show_format_error_popup("형식이 다릅니다!\n(원본 양식 또는 정리된 양식과 일치하지 않습니다.)")
            raise ValueError(f"엑셀 형식이 다릅니다. 현재 열: {current_headers}")

        # 원본(19열)인 경우에만 중간 열 삭제 실행 (7열이면 이미 삭제된 상태이므로 건너뜀)
        if is_original:
            detail_col = current_headers.index("세부색상") + 1
            stock_col = len(current_headers)  # 마지막 열(19번째 열)

            if stock_col - detail_col > 1:
                for c in range(stock_col - 1, detail_col, -1):
                    ws.Columns(c).Delete()

        # 7번째 열(달성재고 열) 헤더를 '달성재고(단위 : EA)'로 통일
        ws.Cells(1, 7).Value = "달성재고(단위 : EA)"

        new_last_col = 7
        for c in range(1, new_last_col + 1):
            if not ws.Columns(c).Hidden:
                ws.Columns(c).ColumnWidth = col_width

        if os.path.exists(output_path):
            os.remove(output_path)

        wb.SaveAs(
            Filename=output_path,
            FileFormat=51,
            Password=password
        )
        return output_path

    finally:
        if wb:
            try: wb.Close(SaveChanges=False)
            except Exception: pass
        try: excel.Quit()
        except Exception: pass
        pythoncom.CoUninitialize()


# ==============================================================================
# [WorkAgent.pyw 자동 연동 작업 목록]
# - 앞으로 새 엑셀 작업 추가 시 위쪽에 함수를 만들고 아래 리스트에 추가하면
#   WorkAgent.pyw 수정 없이 엑셀 탭에 카드가 자동으로 생성됩니다.
# ==============================================================================
EXCEL_TASKS = [
    {
        "id": "inventory",
        "title": "일일 직매재고 현황 자동 변환",
        "desc": "📄  직매재고.xls(x) 파일을 여기에 드래그 앤 드롭하거나 클릭하세요\n\n• 세부색상~달성재고 숨긴 열 삭제  |  • 모든 열 너비 20 통일  |  • 열기 암호 설정 후 바탕화면 저장",
        "func": process_inventory_excel,
    },
]


def run_excel_task(task_id, input_path=None, base_dir=None):
    for task in EXCEL_TASKS:
        if task["id"] == task_id:
            return task["func"](input_path=input_path, base_dir=base_dir)
    raise ValueError(f"등록되지 않은 엑셀 작업입니다: {task_id}")