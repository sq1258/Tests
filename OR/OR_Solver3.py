#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OR_Solver3.py - 线性规划与整数规划综合求解器

功能模块:
  1. load_lp_model_from_excel      - 从 Excel 读取 LP 模型
  2. build_dual_model              - 自动构建对偶问题
  3. transform_to_standard_form   - 化标准型 (松弛/剩余/人工变量)
  4. solve_simplex_two_phase      - 两阶段单纯形法求解 (含 Bland 规则防退化)
  5. analyze_sensitivity           - 影子价格与灵敏度分析
  6. solve_branch_and_bound        - 分支定界法求解整数规划
  7. solve_lp                      - 完整 LP 求解流水线

当原始变量数 < 5 时，自动展示两阶段法求解过程的单纯形表。
"""

import math
import sys

# openpyxl 仅在读取 Excel 时需要，非 Excel 模式可缺省
try:
    from openpyxl import load_workbook
    _HAS_OPENPYXL = True
except ImportError:
    _HAS_OPENPYXL = False

try:
    import matplotlib
    import matplotlib.pyplot as plt
    import numpy as np
    # 设置中文字体 (Windows: SimHei/Microsoft YaHei)
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei',
                                         'WenQuanYi Micro Hei', 'Arial Unicode MS']
    plt.rcParams['axes.unicode_minus'] = False
    _HAS_MATPLOTLIB = True
except ImportError:
    _HAS_MATPLOTLIB = False


# ==================================================================
# Part 1: 辅助工具函数 (Utils)
# ==================================================================

def _fmt(val):
    """格式化数值用于显示"""
    if isinstance(val, float):
        if val == float('inf'):
            return "+inf"
        if val == float('-inf'):
            return "-inf"
        if abs(val) < 1e-10:
            return "0"
        if abs(val - round(val)) < 1e-10:
            return str(int(round(val)))
        return f"{val:.4f}"
    return str(val)


def normalize_model(model):
    """
    补全模型缺失的字段 (var_types, var_bounds)，
    使任意模型都能通过 build_dual_model 等函数处理。
    """
    if "var_types" not in model or not model["var_types"]:
        model["var_types"] = {v: "实数" for v in model["variables"]}
    if "var_bounds" not in model or not model["var_bounds"]:
        model["var_bounds"] = {v: (0.0, math.inf) for v in model["variables"]}
    return model


def print_model(model, title=""):
    """格式化打印线性规划模型"""
    sep = "=" * 60
    print(f"\n{sep}")
    if title:
        print(f"  {title}")
        print(sep)

    obj = model["objectives"][0]
    sense_str = "最大化 (Max)" if obj["sense"] == "max" else "最小化 (Min)"
    terms = []
    for i, v in enumerate(model["variables"]):
        if obj["c"][i] != 0:
            terms.append(f"{_fmt(obj['c'][i])}*{v}")
    print(f"  目标函数: {sense_str}  {' + '.join(terms)}")
    print(f"  决策变量: {', '.join(model['variables'])}")

    if "var_bounds" in model and model["var_bounds"]:
        print(f"  变量边界:")
        for v in model["variables"]:
            lb, ub = model["var_bounds"].get(v, (0.0, math.inf))
            print(f"    {v}: [{_fmt(lb)}, {_fmt(ub)}]")

    print(f"  约束条件 ({len(model['A'])} 条):")
    for i, name in enumerate(model["con_names"]):
        row = model["A"][i]
        terms = []
        for j, v in enumerate(model["variables"]):
            if j < len(row) and row[j] != 0:
                terms.append(f"{_fmt(row[j])}*{v}")
        expr = " + ".join(terms) if terms else "0"
        print(f"    [{name}]  {expr}  {model['con_types'][i]}  {_fmt(model['b'][i])}")
    print(sep)


def print_standard_model(std_model, title=""):
    """格式化打印标准型模型"""
    sep = "-" * 60
    print(f"\n{sep}")
    if title:
        print(f"  {title}")
        print(sep)
    print(f"  统一目标方向: Max")
    print(f"  变量空间: {std_model['variables']}")
    print(f"  原始变量数: {std_model['original_var_count']}")
    print(f"  松弛/剩余变量数: {std_model['slack_var_count']}")
    print(f"  人工变量数: {std_model['artificial_var_count']}")
    print(f"  从 Min 转换: {'是' if std_model['is_converted_from_min'] else '否'}")
    print(f"  初始基变量: {[std_model['variables'][i] for i in std_model['initial_basis']]}")
    print(f"  目标系数 c: [{', '.join(_fmt(x) for x in std_model['c'])}]")
    print(f"  右端项 b:   [{', '.join(_fmt(x) for x in std_model['b'])}]")
    print(sep)


def print_solve_result(solve_result, original_model):
    """格式化打印求解结果"""
    sep = "=" * 60
    print(f"\n{sep}")
    print(f"  求解结果")
    print(sep)

    status_map = {
        "Optimal": "最优解 (Optimal)",
        "Unbounded": "无界解 (Unbounded)",
        "Infeasible": "无可行解 (Infeasible)",
        "Unknown": "未知 (可能循环)"
    }
    print(f"  求解状态: {status_map.get(solve_result['status'], solve_result['status'])}")

    if "message" in solve_result:
        print(f"  说明: {solve_result['message']}")

    if solve_result["status"] != "Optimal":
        print(sep)
        return

    sense = original_model["objectives"][0]["sense"]
    val_label = "最优值 (Max)" if sense == "max" else "最优值 (Min)"
    print(f"  {val_label}: {_fmt(solve_result['optimal_value'])}")
    print(f"  迭代次数: {solve_result.get('iterations', 'N/A')}")
    print(f"  决策变量取值:")
    for var, val in solve_result["solution"].items():
        print(f"    {var} = {_fmt(val)}")
    print(sep)


def print_sensitivity(sensitivity_res, original_model):
    """格式化打印敏感度分析结果"""
    sep = "=" * 60
    print(f"\n{sep}")
    print(f"  影子价格与灵敏度分析")
    print(sep)

    if "message" in sensitivity_res:
        print(f"  {sensitivity_res['message']}")
        print(sep)
        return

    # 资源分析 - 通过约束名映射
    resource_analysis = sensitivity_res["resource_analysis"]
    con_names = original_model["con_names"]
    con_types = original_model["con_types"]

    # 只有不带松弛变量的 == 约束不参与分析，其余约束依次对应
    res_idx = 0
    print(f"\n  [资源/约束分析 (RHS 灵敏度)]")
    for i, name in enumerate(con_names):
        if res_idx >= len(resource_analysis):
            print(f"    -> 约束 [{name}] ({con_types[i]}):")
            print(f"       (等式约束无松弛变量，影子价格请参考对偶变量)")
            continue
        analysis = resource_analysis[res_idx]
        res_idx += 1
        print(f"    -> 约束 [{name}] ({con_types[i]}):")
        print(f"       影子价格 (Shadow Price):     {_fmt(analysis['shadow_price'])}")
        print(f"       允许减少 (Allowable Decrease): {_fmt(analysis['allowable_decrease'])}")
        print(f"       允许增加 (Allowable Increase): {_fmt(analysis['allowable_increase'])}")

    # 系数分析
    print(f"\n  [目标函数系数分析 (价格灵敏度)]")
    for var_name, analysis in sensitivity_res["coefficient_analysis"].items():
        print(f"    -> 变量 [{var_name}] (当前系数: {_fmt(analysis['current_c'])})")
        print(f"       允许减少 (Allowable Decrease): {_fmt(analysis['allowable_decrease'])}")
        print(f"       允许增加 (Allowable Increase): {_fmt(analysis['allowable_increase'])}")

    print(sep)


def print_dual_model(dual_model, title="对偶问题模型"):
    """格式化打印对偶问题模型"""
    print_model(dual_model, title=title)


def print_ilp_result(result, model):
    """格式化打印分支定界法整数规划求解结果"""
    sep = "=" * 60
    print(f"\n{sep}")
    print(f"  整数规划求解结果 (分支定界法)")
    print(sep)

    if result is None or result.get("status") == "Infeasible":
        print("  无可行整数解!")
        print(sep)
        return

    sense = model["objectives"][0]["sense"]
    label = "最优值 (Max)" if sense == "max" else "最优值 (Min)"
    print(f"  求解状态: {result['status']}")
    print(f"  {label}: {_fmt(result['objective_value'])}")
    print(f"  决策变量取值:")
    for var, val in result["variables"].items():
        print(f"    {var} = {_fmt(val)}")
    print(sep)


# ==================================================================
# Part 2: 从 Excel 读取 LP 模型 (ORLoadExcel)
# ==================================================================

def load_lp_model_from_excel(file_path):
    """
    从标准 Excel 模板中读取并构建底层线性规划数据结构。

    Excel 需包含三个工作表:
      - Variables:   变量名 | 数值类型 | 约束类型 | 所需数值(下界) | (上界)
      - Objectives:  方向(最大/最小) | x1 | x2 | ...
      - Constraints: 约束名 | x1系数 | ... | 符号 | b
    """
    if not _HAS_OPENPYXL:
        raise ImportError("读取 Excel 需要 openpyxl 库，请执行: pip install openpyxl")

    wb = load_workbook(file_path, data_only=True)

    # 兼容不同的 sheet 命名: Objectives/Objective, Constraints/Constraint, Variables/Bound
    def _get_sheet(wb, names):
        for name in names:
            if name in wb.sheetnames:
                return wb[name]
        raise KeyError(f"找不到工作表，期望以下名称之一: {names}")

    var_sheet   = _get_sheet(wb, ["Variables", "Bound"])
    obj_sheet   = _get_sheet(wb, ["Objectives", "Objective"])
    con_sheet   = _get_sheet(wb, ["Constraints", "Constraint"])

    # ---------- 1. 读取变量属性 ----------
    variables = []
    var_types = {}
    var_bounds = {}

    for row in var_sheet.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        var_name = str(row[0]).strip()
        v_type = str(row[1]).strip() if row[1] else "实数"
        bound_type = str(row[2]).strip() if row[2] else ""

        variables.append(var_name)
        var_types[var_name] = v_type

        # 解析边界 (下界, 上界)
        lb, ub = 0.0, math.inf  # 默认非负
        if bound_type == "=":
            lb = ub = float(row[3])
        elif bound_type == "<=":
            lb = -math.inf
            ub = float(row[3])
        elif bound_type == ">=":
            lb = float(row[3])
            ub = math.inf
        elif bound_type == "区间":
            lb = float(row[3])
            ub = float(row[4]) if row[4] is not None else math.inf
        elif bound_type == "不可取值":
            lb, ub = -math.inf, math.inf

        var_bounds[var_name] = (lb, ub)

    # ---------- 2. 读取目标函数 ----------
    objectives = []
    header = [cell for cell in next(obj_sheet.iter_rows(max_row=1, values_only=True))]
    var_indices = {name: i for i, name in enumerate(header) if name in variables}

    for row in obj_sheet.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        sense = "max" if "大" in str(row[0]) else "min"

        c_vector = [0.0] * len(variables)
        for var_name, idx in var_indices.items():
            if idx < len(row) and row[idx] is not None:
                c_vector[variables.index(var_name)] = float(row[idx])

        objectives.append({"sense": sense, "c": c_vector})

    # ---------- 3. 读取约束条件 ----------
    con_names = []
    A_matrix = []
    b_vector = []
    con_types = []

    con_header = [cell for cell in next(con_sheet.iter_rows(max_row=1, values_only=True))]
    sign_idx = con_header.index("符号")
    b_idx = con_header.index("b")

    # 优先按变量名匹配列位置（兼容列头为 x1/x2 或 An1/An2 的不同模板）
    con_var_indices = {}
    for vi, vname in enumerate(variables):
        if vname in con_header:
            con_var_indices[vi] = con_header.index(vname)

    for row in con_sheet.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        con_names.append(str(row[0]).strip())
        con_types.append(str(row[sign_idx]).strip())
        b_vector.append(float(row[b_idx]) if row[b_idx] is not None else 0.0)

        a_row = []
        for vi in range(len(variables)):
            if vi in con_var_indices:
                col_idx = con_var_indices[vi]
                val = float(row[col_idx]) if col_idx < len(row) and row[col_idx] is not None else 0.0
            else:
                # fallback: 按位置读取（约束名列之后依次对应变量）
                col_idx = 1 + vi
                val = float(row[col_idx]) if col_idx < len(row) and row[col_idx] is not None else 0.0
            a_row.append(val)
        A_matrix.append(a_row)

    # ---------- 4. 封装标准数据模型 ----------
    lp_model = {
        "variables": variables,
        "var_types": var_types,
        "var_bounds": var_bounds,
        "objectives": objectives,
        "con_names": con_names,
        "A": A_matrix,
        "con_types": con_types,
        "b": b_vector
    }
    return lp_model


# ==================================================================
# Part 3: 构建对偶问题 (GetDualProblem)
# ==================================================================

def build_dual_model(primal_model, obj_index=0):
    """
    自动构建对偶问题模型。

    :param primal_model: 原问题模型字典 (需包含 var_bounds)
    :param obj_index: 指定处理第几个目标函数 (支持多目标接口，默认第一个)
    :return: 结构完全相同的对偶问题模型字典
    """
    # 1. 提取原问题指定的目标函数
    primal_obj = primal_model["objectives"][obj_index]
    p_sense = primal_obj["sense"].lower()
    p_c = primal_obj["c"]
    p_A = primal_model["A"]
    p_b = primal_model["b"]
    p_con_types = primal_model["con_types"]
    p_var_names = primal_model["variables"]
    p_con_names = primal_model["con_names"]
    p_bounds = primal_model["var_bounds"]

    m = len(p_A)      # 原问题约束个数 = 对偶问题变量个数
    n = len(p_A[0])  # 原问题变量个数 = 对偶问题约束个数

    # 2. 确定对偶问题的目标方向
    d_sense = "min" if p_sense == "max" else "max"

    # 3. 对偶问题的目标函数系数 = 原问题的右端项
    d_c = [val for val in p_b]

    # 4. 构建对偶变量的名称与边界
    d_variables = [f"y_{i+1}" for i in range(m)]
    d_var_types = {y: "实数" for y in d_variables}
    d_var_bounds = {}

    for i in range(m):
        y_name = d_variables[i]
        c_type = p_con_types[i]

        if p_sense == "max":
            if c_type in ("<=", "<"):
                d_var_bounds[y_name] = (0.0, math.inf)
            elif c_type in (">=", ">"):
                d_var_bounds[y_name] = (-math.inf, 0.0)
            elif c_type in ("==", "="):
                d_var_bounds[y_name] = (-math.inf, math.inf)
        else:  # primal sense is min
            if c_type in ("<=", "<"):
                d_var_bounds[y_name] = (-math.inf, 0.0)
            elif c_type in (">=", ">"):
                d_var_bounds[y_name] = (0.0, math.inf)
            elif c_type in ("==", "="):
                d_var_bounds[y_name] = (-math.inf, math.inf)

    # 5. 矩阵转置：构建对偶约束矩阵 (n 行 m 列)
    d_A = [[p_A[i][j] for i in range(m)] for j in range(n)]

    # 6. 对偶问题的右端项 = 原问题的目标系数
    d_b = [val for val in p_c]

    # 7. 根据原变量边界，确定对偶约束的符号
    d_con_types = []
    d_con_names = [f"对偶约束_{p_var_names[j]}" for j in range(n)]

    for j in range(n):
        v_name = p_var_names[j]
        lb, ub = p_bounds[v_name]

        if lb == 0.0 and ub == math.inf:
            v_status = ">=0"
        elif lb == -math.inf and ub == 0.0:
            v_status = "<=0"
        elif lb == -math.inf and ub == math.inf:
            v_status = "free"
        else:
            v_status = ">=0" if lb >= 0 else "free"

        if p_sense == "max":
            if v_status == ">=0":
                d_con_types.append(">=")
            elif v_status == "<=0":
                d_con_types.append("<=")
            else:
                d_con_types.append("==")
        else:
            if v_status == ">=0":
                d_con_types.append("<=")
            elif v_status == "<=0":
                d_con_types.append(">=")
            else:
                d_con_types.append("==")

    # 8. 封装并返回完整的对偶问题数据结构
    dual_model = {
        "variables": d_variables,
        "var_types": d_var_types,
        "var_bounds": d_var_bounds,
        "objectives": [{"sense": d_sense, "c": d_c}],
        "con_names": d_con_names,
        "A": d_A,
        "con_types": d_con_types,
        "b": d_b
    }
    return dual_model


# ==================================================================
# Part 4: 化标准型 (GetNormalProblem)
# ==================================================================

def transform_to_standard_form(lp_model, obj_index=0):
    """
    将任意线性规划模型转化为标准型 (为两阶段单纯形法做准备)。
    统一目标为 max，确保 b >= 0，自动添加松弛变量、剩余变量和人工变量。
    """
    # 1. 提取原模型数据
    orig_obj = lp_model["objectives"][obj_index]
    sense = orig_obj["sense"].lower()
    c_orig = list(orig_obj["c"])
    A_orig = [list(row) for row in lp_model["A"]]
    b_orig = list(lp_model["b"])
    con_types = list(lp_model["con_types"])
    var_names = list(lp_model["variables"])

    m = len(A_orig)
    n_orig = len(c_orig)

    # 2. 统一目标函数为 max
    c_max = [val if sense == "max" else -val for val in c_orig]

    # 3. 处理右端项 b_i < 0 的情况
    for i in range(m):
        if b_orig[i] < 0:
            b_orig[i] = -b_orig[i]
            A_orig[i] = [-val for val in A_orig[i]]
            if con_types[i] == "<=":
                con_types[i] = ">="
            elif con_types[i] == ">=":
                con_types[i] = "<="

    # 4. 统计需要增加的变量数量
    slack_surplus_count = 0
    artificial_count = 0
    row_info = []

    for i in range(m):
        if con_types[i] in ("<=", "<"):
            slack_surplus_count += 1
            row_info.append({"type": "slack", "idx": slack_surplus_count - 1})
        elif con_types[i] in (">=", ">"):
            slack_surplus_count += 1
            artificial_count += 1
            row_info.append({"type": "artificial",
                             "slack_idx": slack_surplus_count - 1,
                             "art_idx": artificial_count - 1})
        elif con_types[i] in ("==", "="):
            artificial_count += 1
            row_info.append({"type": "artificial",
                             "slack_idx": None,
                             "art_idx": artificial_count - 1})

    # 5. 构建标准型的全变量名称列表
    std_variables = list(var_names)
    std_variables += [f"s_{i+1}" for i in range(slack_surplus_count)]
    std_variables += [f"a_{i+1}" for i in range(artificial_count)]
    total_vars = len(std_variables)

    # 6. 扩展目标函数系数
    c_std = c_max + [0.0] * (slack_surplus_count + artificial_count)

    # 7. 扩展约束矩阵
    A_std = []
    slack_ptr = 0
    art_ptr = 0

    for i in range(m):
        new_row = list(A_orig[i])
        slack_part = [0.0] * slack_surplus_count
        art_part = [0.0] * artificial_count

        info = row_info[i]
        if info["type"] == "slack":
            slack_part[slack_ptr] = 1.0
            slack_ptr += 1
        elif info["type"] == "artificial":
            if info["slack_idx"] is not None:
                slack_part[slack_ptr] = -1.0  # 剩余变量系数为 -1
                slack_ptr += 1
            art_part[art_ptr] = 1.0
            art_ptr += 1

        new_row.extend(slack_part)
        new_row.extend(art_part)
        A_std.append(new_row)

    # 8. 自动识别初始基变量索引
    initial_basis = []
    slack_ptr = 0
    art_ptr = 0
    for i in range(m):
        info = row_info[i]
        if info["type"] == "slack":
            initial_basis.append(n_orig + slack_ptr)
            slack_ptr += 1
        elif info["type"] == "artificial":
            if info["slack_idx"] is not None:
                slack_ptr += 1
            initial_basis.append(n_orig + slack_surplus_count + art_ptr)
            art_ptr += 1

    # 9. 封装标准型模型
    standard_model = {
        "variables": std_variables,
        "c": c_std,
        "A": A_std,
        "b": b_orig,
        "initial_basis": initial_basis,
        "original_var_count": n_orig,
        "artificial_var_count": artificial_count,
        "slack_var_count": slack_surplus_count,
        "is_converted_from_min": (sense == "min")
    }
    return standard_model


# ==================================================================
# Part 5: 两阶段单纯形法求解 (SolveTwoPhase)
# ==================================================================

def solve_simplex_two_phase(standard_model):
    """
    两阶段单纯形法求解器 (完全手写，不依赖任何外部优化库)
    输入：经过 transform_to_standard_form 转换后的标准型模型
    当原始变量数 < 5 时，自动展示单纯形表迭代过程。
    """
    variables = standard_model["variables"]
    c_orig_std = list(standard_model["c"])  # 原始目标函数系数 (已统一为 max)
    A_orig = [list(row) for row in standard_model["A"]]
    b_orig = list(standard_model["b"])
    initial_basis = list(standard_model["initial_basis"])
    n_orig_vars = standard_model["original_var_count"]
    n_slack = standard_model["slack_var_count"]
    n_art = standard_model["artificial_var_count"]
    n_total = len(variables)
    m = len(A_orig)

    # 辅助函数：计算当前基下的检验数 (Reduced Costs)
    def calc_reduced_costs(tab, bas, obj_coefficients):
        rc = [0.0] * n_total
        for j in range(n_total):
            z_j = 0.0
            for i in range(m):
                c_b = obj_coefficients[bas[i]]
                z_j += c_b * tab[i][j]
            rc[j] = obj_coefficients[j] - z_j
        return rc

    # 辅助函数：打印单纯形表 (当原始变量数 < 5 时展示计算过程)
    def _print_simplex_tableau(tab, bas, obj_coefficients, phase_label, it_num,
                               entering=-1, leaving=-1, leaving_var_idx=-1):
        print(f"\n  ----- {phase_label} 单纯形表 [迭代 {it_num}] -----")
        col_w = 10
        var_col_w = 8   # 基变量列显示宽度 (按终端列计算)

        def _disp_w(s):
            """计算字符串在终端中的显示宽度 (CJK 双宽)"""
            w = 0
            for ch in s:
                w += 2 if ord(ch) > 0x7F else 1
            return w

        def _pad_r(s, width):
            """右对齐填充至指定显示宽度"""
            return " " * max(0, width - _disp_w(s)) + s

        def _pad_l(s, width):
            """左对齐填充至指定显示宽度"""
            return s + " " * max(0, width - _disp_w(s))

        def _fmt_cb(val):
            """格式化 CB 值，阶段二人工变量惩罚系数显示为 -M"""
            if val <= -1e14:
                return "-M"
            return _fmt(val)

        # 列头: CB | 基变量 | b | 各变量系数 ...
        header = _pad_r("CB", col_w) + " | " + _pad_l("基变量", var_col_w) + " | " + _pad_r("b", col_w) + " |"
        for j in range(n_total):
            header += _pad_r(variables[j], col_w)
        print(header)
        print("-" * _disp_w(header))
        # 各基变量行
        for i in range(m):
            bvar = variables[bas[i]]
            cb_val = obj_coefficients[bas[i]]
            row_str = _pad_r(_fmt_cb(cb_val), col_w) + " | " + _pad_l(bvar, var_col_w) + " | " + _pad_r(_fmt(tab[i][-1]), col_w) + " |"
            for j in range(n_total):
                cell = _fmt(tab[i][j])
                if i == leaving and j == entering:
                    # 用方括号标出主元 (出基/入基交叉点)
                    row_str += "[" + _pad_r(cell, col_w - 2) + "]"
                else:
                    row_str += _pad_r(cell, col_w)
            print(row_str)
        # 检验数行 (sigma_j)
        rc_line = " " * col_w + " | " + _pad_l("检验数sigma", var_col_w) + " | "
        obj_val = sum(obj_coefficients[bas[i]] * tab[i][-1] for i in range(m))
        rc_line += _pad_r(_fmt(obj_val), col_w) + " |"
        for j in range(n_total):
            zj = 0.0
            for i in range(m):
                zj += obj_coefficients[bas[i]] * tab[i][j]
            sigma = obj_coefficients[j] - zj
            rc_line += _pad_r(_fmt_cb(sigma), col_w)
        print(rc_line)
        if entering >= 0 and leaving >= 0:
            lv_name = variables[leaving_var_idx] if leaving_var_idx >= 0 else variables[bas[leaving]]
            print(f"  >> 进基变量: {variables[entering]}   出基变量: {lv_name}")
        print("-" * _disp_w(header))

    # 辅助函数：单纯形法核心迭代循环 (转轴核心逻辑)
    def run_simplex_loop(tab, bas, obj_coefficients, max_iters=500,
                         phase_label="", show_tableau=False):
        it = 0
        # 打印初始单纯形表 (迭代 0)
        if show_tableau:
            _print_simplex_tableau(tab, bas, obj_coefficients, phase_label, 0)
        while it < max_iters:
            rc = calc_reduced_costs(tab, bas, obj_coefficients)

            # 最优性检验：找最大的正检验数进基
            entering_var = -1
            max_rc = 1e-9
            for j in range(n_total):
                # 阶段二限制人工变量再进基
                if len(obj_coefficients) == n_total and obj_coefficients[j] == -1e15:
                    continue
                if rc[j] > max_rc:
                    max_rc = rc[j]
                    entering_var = j

            if entering_var == -1:
                return "Optimal", it, rc  # 找不到进基变量，达到当前目标最优

            # 选出基变量 (最小比值原则)
            leaving_row = -1
            min_ratio = float('inf')
            tied_rows = []
            for i in range(m):
                val = tab[i][entering_var]
                if val > 1e-9:
                    ratio = tab[i][-1] / val
                    if ratio < min_ratio - 1e-9:
                        min_ratio = ratio
                        leaving_row = i
                        tied_rows = [i]
                    elif abs(ratio - min_ratio) <= 1e-9:
                        tied_rows.append(i)

            if leaving_row == -1:
                return "Unbounded", it, rc  # 无法出基，原问题无界

            # 退化检测: 最小比值 ~ 0 => 处于退化顶点 (基变量取值为 0)
            # 多个基可行解对应同一顶点，朴素 Dantzig 规则可能循环。
            # 回退到 Bland 规则: 进基选下标最小的正检验数变量，出基在并列行中
            # 选基变量下标最小者。Bland 规则理论上保证单纯形法不会循环。
            if min_ratio < 1e-9:
                # (a) 重新以 Bland 规则选进基变量: 下标最小的正检验数变量
                blad_entering = -1
                for j in range(n_total):
                    if len(obj_coefficients) == n_total and obj_coefficients[j] == -1e15:
                        continue
                    if rc[j] > 1e-9:
                        blad_entering = j
                        break
                if blad_entering != -1:
                    entering_var = blad_entering
                    # (b) 用新进基变量重做比值检验
                    leaving_row = -1
                    min_ratio = float('inf')
                    tied_rows = []
                    for i in range(m):
                        val = tab[i][entering_var]
                        if val > 1e-9:
                            ratio = tab[i][-1] / val
                            if ratio < min_ratio - 1e-9:
                                min_ratio = ratio
                                leaving_row = i
                                tied_rows = [i]
                            elif abs(ratio - min_ratio) <= 1e-9:
                                tied_rows.append(i)
                    if leaving_row == -1:
                        return "Unbounded", it, rc
                    # (c) 并列行中选基变量下标最小者 (Bland 出基规则)
                    if len(tied_rows) > 1:
                        best_idx = None
                        best_basis_var = float('inf')
                        for r in tied_rows:
                            bv = bas[r]
                            if bv < best_basis_var:
                                best_basis_var = bv
                                best_idx = r
                        leaving_row = best_idx
                # blad_entering == -1 时无正检验数变量，保持原选择即可

            # 保存旧出基变量索引 (用于表格显示出基变量名)
            old_leaving_idx = bas[leaving_row]

            # 旋转操作 (手写 Gauss-Jordan 消元)
            pivot_element = tab[leaving_row][entering_var]
            for j in range(len(tab[leaving_row])):
                tab[leaving_row][j] /= pivot_element

            for i in range(m):
                if i != leaving_row:
                    factor = tab[i][entering_var]
                    for j in range(len(tab[i])):
                        tab[i][j] -= factor * tab[leaving_row][j]

            # 更新基变量 (先更新再打印，确保 CB 和检验数正确)
            bas[leaving_row] = entering_var
            it += 1

            # 打印转轴后的单纯形表 (此时基变量已更新, CB 和检验数正确)
            if show_tableau:
                _print_simplex_tableau(tab, bas, obj_coefficients, phase_label, it,
                                       entering=entering_var, leaving=leaving_row,
                                       leaving_var_idx=old_leaving_idx)

        return "Unknown", it, None

    # ================================================================
    #  [阶段一] 消除人工变量
    #  目标：最小化人工变量之和 => 最大化 w = -(a_1 + a_2 + ...)
    # ================================================================

    # 1. 初始化阶段一单纯形表 (保留全维度列空间，方便后续后处理)
    phase1_tableau = [list(row) + [b_orig[i]] for i, row in enumerate(A_orig)]
    phase1_basis = list(initial_basis)

    # 2. 构建阶段一的目标函数：人工变量系数为 -1.0，其余为 0.0
    phase1_c = [0.0] * n_total
    for i in range(n_total - n_art, n_total):
        phase1_c[i] = -1.0

    # 3. 运行阶段一迭代
    show_tab = (n_orig_vars < 5)  # 原始变量数 < 5 时展示计算过程
    p1_status, p1_iters, _ = run_simplex_loop(
        phase1_tableau, phase1_basis, phase1_c,
        phase_label="阶段一(消人工变量)", show_tableau=show_tab)

    if p1_status == "Unknown":
        return {"status": "Unknown", "message": "两阶段法：阶段一达到最大迭代次数，可能陷入循环。"}

    # 4. 检查阶段一的最优目标值是否为 0
    phase1_obj_val = sum(phase1_c[phase1_basis[i]] * phase1_tableau[i][-1] for i in range(m))
    if abs(phase1_obj_val) > 1e-5:
        return {"status": "Infeasible", "message": "两阶段法：原问题无可行解 (人工变量无法消除)"}

    # ================================================================
    #  [阶段二] 求解原问题
    #  目标：恢复原目标函数系数，物理删除人工变量列后求解
    # ================================================================

    # 1. 复制阶段一最终单纯形表作为阶段二起点
    phase2_tableau = [list(row) for row in phase1_tableau]
    phase2_basis = list(phase1_basis)

    # 2. 特殊退化处理：残留人工变量仍在基中 (取值必定为 0)，强制转轴交换出去
    if show_tab and any(phase2_basis[i] >= (n_total - n_art) for i in range(m)):
        print("\n  ----- 退化处理: 残留人工变量强制转轴 -----")
    for i in range(m):
        if phase2_basis[i] >= (n_total - n_art):
            swapped = False
            for j in range(n_total - n_art):
                if j not in phase2_basis and abs(phase2_tableau[i][j]) > 1e-5:
                    if show_tab:
                        print(f"  >> 行{i}: 人工变量 {variables[phase2_basis[i]]} 换出, "
                              f"{variables[j]} 换入")
                    pivot_element = phase2_tableau[i][j]
                    for col in range(len(phase2_tableau[i])):
                        phase2_tableau[i][col] /= pivot_element
                    for row_idx in range(m):
                        if row_idx != i:
                            factor = phase2_tableau[row_idx][j]
                            for col in range(len(phase2_tableau[row_idx])):
                                phase2_tableau[row_idx][col] -= factor * phase2_tableau[i][col]
                    phase2_basis[i] = j
                    swapped = True
                    break
            if not swapped:
                if show_tab:
                    print(f"  >> 行{i}: 人工变量 {variables[phase2_basis[i]]} 无法换出"
                          " (冗余约束, 将删除该行)")

    # 3. 物理删除人工变量列及冗余约束行
    #    阶段一结束后人工变量已归零，阶段二无需保留这些列
    if n_art > 0:
        # 3a. 删除冗余约束行 (人工变量仍在基中且无法换出 => 该约束是冗余的)
        redundant_rows = {i for i in range(m)
                          if phase2_basis[i] >= (n_total - n_art)}
        if redundant_rows:
            phase2_tableau = [row for i, row in enumerate(phase2_tableau)
                              if i not in redundant_rows]
            phase2_basis = [b for i, b in enumerate(phase2_basis)
                            if i not in redundant_rows]
            m = len(phase2_tableau)

        # 3b. 物理删除人工变量列 (保留末尾的 b 列)
        art_start = n_total - n_art
        phase2_tableau = [row[:art_start] + [row[-1]] for row in phase2_tableau]
        variables = variables[:art_start]
        n_total = len(variables)
        n_art = 0

    # 4. 构建阶段二目标函数系数 (仅含原始与松弛变量, 无需 -M 惩罚)
    phase2_c = list(c_orig_std[:n_total])

    # 5. 运行阶段二迭代
    p2_status, p2_iters, final_rc = run_simplex_loop(
        phase2_tableau, phase2_basis, phase2_c,
        phase_label="阶段二(求原问题最优)", show_tableau=show_tab)

    if p2_status == "Unbounded":
        return {"status": "Unbounded", "message": "两阶段法：原问题无界!"}
    if p2_status == "Unknown":
        return {"status": "Unknown", "message": "两阶段法：阶段二达到最大迭代次数，可能陷入循环。"}

    # 5. 提取并恢复全空间的解字典
    full_solution = {var: 0.0 for var in variables}
    for i in range(m):
        full_solution[variables[phase2_basis[i]]] = phase2_tableau[i][-1]

    # 6. 计算最终最优目标值
    opt_val = sum(c_orig_std[phase2_basis[i]] * phase2_tableau[i][-1] for i in range(m))
    if standard_model["is_converted_from_min"]:
        opt_val = -opt_val

    # 7. 为灵敏度分析重新计算一次干净的、不含惩罚项的真实检验数
    clean_rc = calc_reduced_costs(phase2_tableau, phase2_basis, c_orig_std)

    return {
        "status": "Optimal",
        "optimal_value": opt_val,
        "solution": {v: full_solution[v] for v in variables[:n_orig_vars]},
        "full_solution": full_solution,
        "final_tableau": phase2_tableau,
        "final_basis": phase2_basis,
        "reduced_costs": clean_rc,
        "iterations": p1_iters + p2_iters
    }


# ==================================================================
# Part 6: 灵敏度分析 (AnalyzeSensitivity)
# ==================================================================

def analyze_sensitivity(standard_model, solve_result):
    """
    影子价格与灵敏度分析器。
    输入：标准模型字典，以及单纯形法返回的求解结果字典

    分析内容:
      1. 资源约束分析 (右端项 b 的灵敏度)
         - 影子价格 (Shadow Price): 资源增加 1 单位时目标函数的改善量
         - b 的允许波动范围: 保持最优基不变的 b 增减量
      2. 目标函数系数分析 (价值系数 c 的灵敏度)
         - c 的允许波动范围: 保持最优基不变的 c 增减量
    """
    if solve_result["status"] != "Optimal":
        return {"message": "模型未成功求解或无最优解，无法进行灵敏度分析。"}

    # 1. 基础数据准备
    variables = standard_model["variables"]
    c_std = list(standard_model["c"])
    tableau = solve_result["final_tableau"]
    basis = solve_result["final_basis"]
    rc = solve_result["reduced_costs"]

    n_orig = standard_model["original_var_count"]
    n_slack = standard_model["slack_var_count"]
    n_art = standard_model["artificial_var_count"]
    m = len(tableau)

    # 2. 提取逆基矩阵 B_inv
    B_inv = []
    for i in range(m):
        B_inv_row = tableau[i][n_orig: n_orig + n_slack]
        B_inv.append(B_inv_row)

    # 3. 计算影子价格
    shadow_prices = []
    for i in range(n_slack):
        slack_idx = n_orig + i
        shadow_prices.append(abs(rc[slack_idx]))

    # 4. 计算右端项 b 的允许波动范围
    current_rhs = [tableau[i][-1] for i in range(m)]
    b_ranges = []

    for k in range(n_slack):
        lower_delta = float('-inf')
        upper_delta = float('inf')

        for i in range(m):
            aik = B_inv[i][k] if k < len(B_inv[i]) else 0.0
            if aik > 1e-9:
                lower_delta = max(lower_delta, -current_rhs[i] / aik)
            elif aik < -1e-9:
                upper_delta = min(upper_delta, -current_rhs[i] / aik)

        b_ranges.append({
            "shadow_price": shadow_prices[k],
            "allowable_decrease": abs(lower_delta) if lower_delta != float('-inf') else float('inf'),
            "allowable_increase": upper_delta if upper_delta != float('inf') else float('inf')
        })

    # 5. 计算目标函数系数 c 的允许波动范围
    c_ranges = {}
    for j in range(n_orig):
        var_name = variables[j]
        if j not in basis:
            # 非基变量：允许增加无限，允许减少量为检验数绝对值
            c_ranges[var_name] = {
                "current_c": c_std[j] if not standard_model["is_converted_from_min"] else -c_std[j],
                "allowable_decrease": float('inf'),
                "allowable_increase": abs(rc[j])
            }
        else:
            # 基变量：遍历该行非基列系数计算比值
            row_idx = basis.index(j)
            lower_delta = float('-inf')
            upper_delta = float('inf')

            for col in range(n_orig + n_slack):
                if col in basis:
                    continue
                val = tableau[row_idx][col]
                if val > 1e-9:
                    upper_delta = min(upper_delta, abs(rc[col]) / val)
                elif val < -1e-9:
                    lower_delta = max(lower_delta, -abs(rc[col]) / val)

            dec = abs(lower_delta) if lower_delta != float('-inf') else float('inf')
            inc = upper_delta if upper_delta != float('inf') else float('inf')
            if standard_model["is_converted_from_min"]:
                dec, inc = inc, dec

            c_ranges[var_name] = {
                "current_c": c_std[j] if not standard_model["is_converted_from_min"] else -c_std[j],
                "allowable_decrease": dec,
                "allowable_increase": inc
            }

    return {
        "resource_analysis": b_ranges,
        "coefficient_analysis": c_ranges
    }


# ==================================================================
# Part 7: 分支定界法 - 整数规划求解 (BranchAndBound)
# ==================================================================

def solve_branch_and_bound(model_data):
    """
    分支定界法求解整数规划问题。
    内部使用自带的 LP 松弛求解器 (对偶单纯形机制)。

    :param model_data: 线性规划模型字典 (需包含 var_types 标注整型变量)
    :return: {"status": "Optimal", "objective_value": ..., "variables": {...}}
             或 None (无可行整数解)
    """
    obj_info = model_data["objectives"][0]
    sense, c_orig = obj_info["sense"], list(obj_info["c"])
    if sense == "min":
        c_orig = [-val for val in c_orig]

    vars_list, var_types = model_data["variables"], model_data["var_types"]
    var_bounds, A_orig, b_orig = model_data["var_bounds"], model_data["A"], model_data["b"]
    con_types = model_data["con_types"]

    # 识别需要取整的变量
    integer_indices = [i for i, v in enumerate(vars_list) if "整型" in var_types.get(v, "")]
    global_best = {"obj": -math.inf, "x": None}

    # 基础约束初始化 (结合 A 矩阵与 Bounds)
    base_constraints = [(list(row), t, b) for row, t, b in zip(A_orig, con_types, b_orig)]
    for i, var in enumerate(vars_list):
        lb, ub = var_bounds[var]
        if lb != -math.inf and lb != 0.0:
            row = [0.0] * len(vars_list)
            row[i] = 1.0
            base_constraints.append((row, ">=", lb))
        if ub != math.inf:
            row = [0.0] * len(vars_list)
            row[i] = 1.0
            base_constraints.append((row, "<=", ub))

    def solve_lp_relaxation(extra_constraints):
        """内部 LP 松弛求解器 (对偶单纯形法)"""
        all_cons = base_constraints + extra_constraints
        # 变量映射：自由变量拆为两个非负变量，有下界的变量做平移
        var_mapping, curr_idx = [], 0
        for i, var in enumerate(vars_list):
            lb, ub = var_bounds[var]
            if lb == -math.inf and ub == math.inf:
                var_mapping.append(('free', curr_idx, curr_idx + 1))
                curr_idx += 2
            else:
                var_mapping.append(('shift', curr_idx, lb if lb != -math.inf else 0.0))
                curr_idx += 1

        lp_num_vars = curr_idx
        lp_c, c_shift_constant = [0.0] * lp_num_vars, 0.0
        for i, mapping in enumerate(var_mapping):
            if mapping[0] == 'free':
                lp_c[mapping[1]], lp_c[mapping[2]] = c_orig[i], -c_orig[i]
            else:
                lp_c[mapping[1]] = c_orig[i]
                c_shift_constant += c_orig[i] * mapping[2]

        lp_A, lp_b = [], []
        for row_coef, c_type, val_b in all_cons:
            new_row, new_b = [0.0] * lp_num_vars, val_b
            for i, mapping in enumerate(var_mapping):
                if mapping[0] == 'free':
                    new_row[mapping[1]], new_row[mapping[2]] = row_coef[i], -row_coef[i]
                else:
                    new_row[mapping[1]] = row_coef[i]
                    new_b -= row_coef[i] * mapping[2]
            if c_type == ">=":
                new_row = [-v for v in new_row]
                new_b = -new_b
            lp_A.append(new_row)
            lp_b.append(new_b)

        # 构建单纯形表并运行对偶机制转正基底
        num_constraints = len(lp_A)
        n_all = lp_num_vars + num_constraints
        tab = []
        for i in range(num_constraints):
            row = list(lp_A[i]) + [0.0] * num_constraints + [lp_b[i]]
            row[lp_num_vars + i] = 1.0
            tab.append(row)
        tab.append([-v for v in lp_c] + [0.0] * num_constraints + [0.0])

        # 对偶单纯形：先修正负右端项
        while True:
            pivot_row = -1
            min_b = -1e-9
            for i in range(num_constraints):
                if tab[i][n_all] < min_b:
                    min_b = tab[i][n_all]
                    pivot_row = i
            if pivot_row == -1:
                break
            pivot_col = -1
            min_ratio = math.inf
            for j in range(n_all):
                if tab[pivot_row][j] < -1e-9:
                    ratio = tab[num_constraints][j] / tab[pivot_row][j]
                    if ratio < min_ratio:
                        min_ratio = ratio
                        pivot_col = j
            if pivot_col == -1:
                return None
            p_val = tab[pivot_row][pivot_col]
            tab[pivot_row] = [v / p_val for v in tab[pivot_row]]
            for i in range(len(tab)):
                if i != pivot_row:
                    factor = tab[i][pivot_col]
                    tab[i] = [v - factor * pv for v, pv in zip(tab[i], tab[pivot_row])]

        # 主单纯形迭代
        while True:
            pivot_col = -1
            min_val = -1e-9
            for j in range(n_all):
                if tab[num_constraints][j] < min_val:
                    min_val = tab[num_constraints][j]
                    pivot_col = j
            if pivot_col == -1:
                break
            pivot_row = -1
            min_ratio = math.inf
            for i in range(num_constraints):
                val = tab[i][pivot_col]
                if val > 1e-9:
                    ratio = tab[i][n_all] / val
                    if ratio < min_ratio:
                        min_ratio = ratio
                        pivot_row = i
            if pivot_row == -1:
                return None
            p_val = tab[pivot_row][pivot_col]
            tab[pivot_row] = [v / p_val for v in tab[pivot_row]]
            for i in range(len(tab)):
                if i != pivot_row:
                    factor = tab[i][pivot_col]
                    tab[i] = [v - factor * pv for v, pv in zip(tab[i], tab[pivot_row])]

        # 解的逆变换
        sol_lp = [0.0] * lp_num_vars
        for j in range(lp_num_vars):
            col_vals = [tab[i][j] for i in range(num_constraints)]
            if col_vals.count(1.0) == 1 and col_vals.count(0.0) == num_constraints - 1:
                sol_lp[j] = tab[col_vals.index(1.0)][n_all]
        orig_sol = [0.0] * len(vars_list)
        for i, mapping in enumerate(var_mapping):
            if mapping[0] == 'free':
                orig_sol[i] = sol_lp[mapping[1]] - sol_lp[mapping[2]]
            else:
                orig_sol[i] = sol_lp[mapping[1]] + mapping[2]
        return tab[num_constraints][n_all] + c_shift_constant, orig_sol

    # 分支定界搜索树记录
    bb_tree = []
    _node_counter = [0]

    def _record_node(parent_id, lp_sol, lp_obj, status, branch_info=None):
        nid = _node_counter[0]
        _node_counter[0] += 1
        bb_tree.append({
            "id": nid, "parent_id": parent_id,
            "lp_sol": list(lp_sol) if lp_sol else None,
            "lp_obj": lp_obj,
            "status": status,
            "branch_info": branch_info
        })
        return nid

    # 分支定界 DFS 逻辑
    def bb_dfs(extra_constraints, parent_id=None, branch_info=None):
        nonlocal global_best
        lp_res = solve_lp_relaxation(extra_constraints)
        if lp_res is None:
            _record_node(parent_id, None, None, "infeasible", branch_info)
            return
        if lp_res[0] <= global_best["obj"] + 1e-7:
            _record_node(parent_id, lp_res[1], lp_res[0], "pruned", branch_info)
            return
        lp_obj, lp_sol = lp_res

        # 寻找最违分数变量进行分支
        b_var, max_frac = -1, -1.0
        for idx in integer_indices:
            frac = abs(lp_sol[idx] - round(lp_sol[idx]))
            if frac > 1e-5 and frac > max_frac:
                max_frac = frac
                b_var = idx

        if b_var == -1:
            # 所有整数变量已满足整数约束
            is_new_best = lp_obj > global_best["obj"]
            _record_node(parent_id, lp_sol, lp_obj, "integer", branch_info)
            if is_new_best:
                global_best["obj"] = lp_obj
                global_best["x"] = lp_sol
            return

        nid = _record_node(parent_id, lp_sol, lp_obj, "branched", branch_info)

        # 分支：向下取整 (<= floor) 和向上取整 (>= ceil)
        var_val = lp_sol[b_var]
        l_row, r_row = [0.0] * len(vars_list), [0.0] * len(vars_list)
        l_row[b_var], r_row[b_var] = 1.0, 1.0
        floor_val = float(math.floor(var_val))
        ceil_val = float(math.ceil(var_val))
        bb_dfs(extra_constraints + [(l_row, "<=", floor_val)],
               parent_id=nid,
               branch_info=(vars_list[b_var], "<=", floor_val))
        bb_dfs(extra_constraints + [(r_row, ">=", ceil_val)],
               parent_id=nid,
               branch_info=(vars_list[b_var], ">=", ceil_val))

    bb_dfs([])
    if global_best["x"] is None:
        return {"status": "Infeasible", "objective_value": None,
                "variables": {}, "bb_tree": bb_tree}
    return {
        "status": "Optimal",
        "objective_value": round(global_best["obj"] if sense == "max" else -global_best["obj"], 4),
        "variables": {vars_list[i]: round(global_best["x"][i], 4) for i in range(len(vars_list))},
        "bb_tree": bb_tree
    }


# ==================================================================
# Part 7b: 分支定界法 2D 可视化 (仅 2 变量时自动绘制)
# ==================================================================

def plot_branch_and_bound_2d(model, bb_tree, result):
    """
    当变量数为 2 时，绘制分支定界法的 2D 可行域图和搜索树。
    左图: 可行域 + 约束线 + 分支切割线 + LP松弛解 + 最优整数解
    右图: 分支定界搜索树
    """
    vars_list = model["variables"]
    obj_info = model["objectives"][0]
    sense = obj_info["sense"]
    A = model["A"]
    b_vals = model["b"]
    con_types = model["con_types"]
    var_bounds = model["var_bounds"]
    con_names = model.get("con_names",
                          [f"C{i+1}" for i in range(len(A))])

    # 构建基础约束 (含变量边界)
    base_constraints = []
    for i in range(len(A)):
        base_constraints.append((list(A[i]), con_types[i], b_vals[i], con_names[i]))
    for i, var in enumerate(vars_list):
        lb, ub = var_bounds[var]
        if lb != -math.inf and lb != 0.0:
            r = [0.0] * 2; r[i] = 1.0
            base_constraints.append((r, ">=", lb, f"{var}>={lb}"))
        if ub != math.inf:
            r = [0.0] * 2; r[i] = 1.0
            base_constraints.append((r, "<=", ub, f"{var}<={ub}"))

    # 计算绘图范围 (基于 LP 解和最优解, 更紧凑)
    all_x, all_y = [0.0], [0.0]
    for node in bb_tree:
        if node["lp_sol"] is not None:
            all_x.append(node["lp_sol"][0])
            all_y.append(node["lp_sol"][1])
    if result and result.get("variables"):
        all_x.append(result["variables"][vars_list[0]])
        all_y.append(result["variables"][vars_list[1]])
    for row, _, bv, _ in base_constraints:
        a1, a2 = row[0], row[1]
        if a1 > 0 and bv != math.inf:
            all_x.append(bv / a1)
        if a2 > 0 and bv != math.inf:
            all_y.append(bv / a2)
    x_max = max(all_x) + 1.5
    y_max = max(all_y) + 1.5
    x_min = -0.5
    y_min = -0.5

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))

    # ===== 左图: 2D 可行域 =====
    x1_arr = np.linspace(x_min, x_max, 400)
    x2_lo = np.full_like(x1_arr, y_min)
    x2_hi = np.full_like(x1_arr, y_max)

    for row, ct, bv, name in base_constraints:
        a1, a2 = row[0], row[1]
        if abs(a2) > 1e-10:
            x2_line = (bv - a1 * x1_arr) / a2
            if ct == "<=":
                x2_hi = np.minimum(x2_hi, x2_line)
            elif ct == ">=":
                x2_lo = np.maximum(x2_lo, x2_line)
            else:
                x2_hi = np.minimum(x2_hi, x2_line)
                x2_lo = np.maximum(x2_lo, x2_line)
            ax1.plot(x1_arr, x2_line, 'b-', linewidth=1, alpha=0.4)
            xm = x_max / 2
            ym = (bv - a1 * xm) / a2
            if y_min <= ym <= y_max:
                ax1.annotate(name, (xm, ym), fontsize=7, color='navy',
                             ha='center', va='bottom')
        elif abs(a1) > 1e-10:
            x1_vert = bv / a1
            ax1.axvline(x=x1_vert, color='b', linewidth=1, alpha=0.4)

    # 可行域着色
    mask = x2_lo <= x2_hi
    if mask.any():
        ax1.fill_between(x1_arr[mask], x2_lo[mask], x2_hi[mask],
                         alpha=0.12, color='green', label='LP松弛可行域')

    # 分支切割线
    branch_cuts = set()
    for node in bb_tree:
        bi = node.get("branch_info")
        if bi and node["status"] == "branched":
            var_name, op, val = bi
            var_idx = vars_list.index(var_name)
            branch_cuts.add((var_idx, op, val))

    cut_colors = ['red', 'darkorange', 'purple', 'brown', 'magenta', 'teal']
    for i, (var_idx, op, val) in enumerate(sorted(branch_cuts)):
        color = cut_colors[i % len(cut_colors)]
        if var_idx == 0:
            ax1.axvline(x=val, color=color, linestyle='--', linewidth=1.5, alpha=0.7)
            ax1.text(val, y_max - 0.3, f"{vars_list[var_idx]}{op}{val}",
                     color=color, fontsize=7, ha='center', va='top')
        else:
            ax1.axhline(y=val, color=color, linestyle='--', linewidth=1.5, alpha=0.7)
            ax1.text(x_max - 0.2, val, f"{vars_list[var_idx]}{op}{val}",
                     color=color, fontsize=7, ha='right', va='center')

    # LP 松弛解
    for node in bb_tree:
        if node["lp_sol"] is None:
            continue
        x, y = node["lp_sol"][0], node["lp_sol"][1]
        st = node["status"]
        if st == "branched":
            ax1.plot(x, y, 'o', color='#2196F3', markersize=7, zorder=5)
        elif st == "integer":
            ax1.plot(x, y, '^', color='#4CAF50', markersize=9, zorder=5)
        elif st == "pruned":
            ax1.plot(x, y, 'x', color='gray', markersize=7, zorder=5)
        ax1.annotate(f"N{node['id']}", (x, y), fontsize=6,
                     xytext=(4, 4), textcoords='offset points')

    # 最优整数解
    if result and result.get("variables"):
        ox = result["variables"][vars_list[0]]
        oy = result["variables"][vars_list[1]]
        ax1.plot(ox, oy, '*', color='red', markersize=16, zorder=10,
                 label=f'最优整数解 ({_fmt(ox)}, {_fmt(oy)})')

    ax1.set_xlim(x_min, x_max)
    ax1.set_ylim(y_min, y_max)
    ax1.set_xlabel(vars_list[0], fontsize=11)
    ax1.set_ylabel(vars_list[1], fontsize=11)
    ax1.set_title('分支定界法 2D 可行域', fontsize=13)
    ax1.legend(loc='upper right', fontsize=8)
    ax1.grid(True, alpha=0.3)

    # ===== 右图: B&B 搜索树 =====
    ax2.set_title('分支定界搜索树', fontsize=13)
    ax2.axis('off')

    if not bb_tree:
        ax2.text(0.5, 0.5, "无搜索树数据", ha='center', va='center',
                 fontsize=14, transform=ax2.transAxes)
    else:
        # 树布局
        children_map = {}
        for n in bb_tree:
            children_map.setdefault(n["parent_id"], []).append(n["id"])

        positions = {}
        leaf_x = [0]

        def layout(nid, depth):
            kids = children_map.get(nid, [])
            if not kids:
                positions[nid] = (leaf_x[0], -depth)
                leaf_x[0] += 1
                return
            for kid in kids:
                layout(kid, depth + 1)
            xs = [positions[k][0] for k in kids]
            positions[nid] = (sum(xs) / len(xs), -depth)

        roots = children_map.get(None, [])
        for r in roots:
            layout(r, 0)

        # 归一化坐标到 [0.05, 0.95] x [0.05, 0.95]
        all_x = [p[0] for p in positions.values()]
        all_y = [p[1] for p in positions.values()]
        x_span = max(all_x) - min(all_x) if max(all_x) > min(all_x) else 1
        max_depth = max(abs(y) for y in all_y) if any(y != 0 for y in all_y) else 1
        for nid in positions:
            px, py = positions[nid]
            nx = 0.1 + (px - min(all_x)) / x_span * 0.8
            ny = 0.92 - abs(py) / max_depth * 0.8
            positions[nid] = (nx, ny)

        # 画边
        for n in bb_tree:
            if n["parent_id"] is not None and n["parent_id"] in positions:
                px, py = positions[n["parent_id"]]
                cx, cy = positions[n["id"]]
                ax2.annotate('', xy=(cx, cy + 0.03), xytext=(px, py - 0.03),
                             xycoords='axes fraction',
                             arrowprops=dict(arrowstyle='->', color='gray', lw=1))
                bi = n.get("branch_info")
                if bi:
                    var_name, op, val = bi
                    mx, my = (px + cx) / 2, (py + cy) / 2
                    ax2.text(mx, my, f"{var_name}{op}{int(val)}", fontsize=7,
                             ha='center', va='center', color='red',
                             bbox=dict(boxstyle='round,pad=0.15',
                                       facecolor='white', alpha=0.85),
                             transform=ax2.transAxes)

        # 画节点
        status_cfg = {
            "branched":   ("#4A90D9", "white", "分支"),
            "integer":    ("#27AE60", "white", "整数解"),
            "infeasible": ("#E74C3C", "white", "不可行"),
            "pruned":     ("#95A5A6", "white", "剪枝"),
        }
        for n in bb_tree:
            x, y = positions[n["id"]]
            fc, tc, label = status_cfg.get(n["status"], ("gray", "white", n["status"]))
            if n["lp_sol"] is not None:
                obj_disp = n["lp_obj"] if sense == "max" else -n["lp_obj"]
                text = (f"N{n['id']}\n"
                        f"({_fmt(n['lp_sol'][0])}, {_fmt(n['lp_sol'][1])})\n"
                        f"z={_fmt(obj_disp)}\n[{label}]")
            else:
                text = f"N{n['id']}\n[{label}]"
            ax2.text(x, y, text, ha='center', va='center', fontsize=7,
                     bbox=dict(boxstyle='round,pad=0.3', facecolor=fc,
                               edgecolor='black', alpha=0.9),
                     color=tc, transform=ax2.transAxes)

    plt.tight_layout()

    # 保存
    fname = "branch_and_bound_2d.png"
    plt.savefig(fname, dpi=150, bbox_inches='tight')
    print(f"\n[INFO] 分支定界图已保存至: {fname}")

    # 尝试显示
    try:
        plt.show()
    except Exception:
        pass
    plt.close()


# ==================================================================
# Part 8: 内置示例模型 (SampleModels)
# ==================================================================

def get_sample_model_1():
    """SampleModel1 - 六变量多目标生产模型示例"""
    return {
        "variables": ["x1", "x2", "x3", "c1", "c2", "y1"],
        "var_types": {
            "x1": "整型", "x2": "非负值", "x3": "非负整型",
            "c1": "整型", "c2": "非负值", "y1": "实数"
        },
        "var_bounds": {
            "x1": (0.0, 1.0),
            "x2": (0.0, 3.0),
            "x3": (4.0, math.inf),
            "c1": (-5.0, 5.0),
            "c2": (2.0, 9.0),
            "y1": (-math.inf, math.inf)
        },
        "objectives": [
            {"sense": "max", "c": [50.0, 40.0, 70.0, 0.0, 0.0, 0.0]},
            {"sense": "min", "c": [2.0, 3.0, 1.0, 0.5, 0.1, 0.0]}
        ],
        "con_names": ["资源a", "资源b", "资源c"],
        "A": [
            [2.0, 1.0, 4.0, 1.0, 0.0, 0.0],
            [1.0, 3.0, 2.0, 0.0, 1.0, -1.0],
            [0.0, 1.0, 2.0, 1.0, 1.0, 0.0]
        ],
        "con_types": ["<=", "<=", "<="],
        "b": [120.0, 150.0, 80.0]
    }


def get_sample_model_2():
    """SampleModel2 - 混合约束类型示例 (<=, >=, ==)"""
    return {
        "variables": ["x1", "x2"],
        "objectives": [{"sense": "max", "c": [2.0, 3.0]}],
        "con_names": ["约束1", "约束2", "约束3"],
        "A": [
            [1.0, 2.0],   #  x1 + 2x2 <= 8
            [4.0, 0.0],   # 4x1       >= 16
            [2.0, 1.0]    # 2x1 +  x2 == 10
        ],
        "con_types": ["<=", ">=", "=="],
        "b": [8.0, 16.0, 10.0]
    }


def get_production_model():
    """生产模型 - max 3x1 + 5x2"""
    return {
        "variables": ["x1", "x2"],
        "objectives": [{"sense": "max", "c": [3.0, 5.0]}],
        "con_names": ["材料限制", "最低产量约束"],
        "A": [
            [1.0, 2.0],
            [1.0, 1.0]
        ],
        "con_types": ["<=", ">="],
        "b": [8.0, 5.0]
    }


def get_ilp_sample_model():
    """整数规划示例 - max 4x1 + 5x2, x1, x2 为非负整数"""
    return {
        "variables": ["x1", "x2"],
        "var_types": {"x1": "整型", "x2": "整型"},
        "var_bounds": {"x1": (0.0, math.inf), "x2": (0.0, math.inf)},
        "objectives": [{"sense": "max", "c": [4.0, 5.0]}],
        "con_names": ["约束1", "约束2"],
        "A": [
            [3.0, 4.0],
            [5.0, 2.0]
        ],
        "con_types": ["<=", "<="],
        "b": [12.0, 10.0]
    }


# ==================================================================
# Part 9: 完整 LP 求解流水线 (SolveProblem)
# ==================================================================

def solve_lp(model, obj_index=0, solve_dual=False, verbose=True):
    """
    完整的 LP 求解流水线:
        原问题展示 -> 对偶问题构建 -> 标准型转换 -> 两阶段法求解 -> 灵敏度分析
        (可选) 对偶问题求解

    :param model: 线性规划模型字典
    :param obj_index: 使用的目标函数索引
    :param solve_dual: 是否同时求解对偶问题
    :param verbose: 是否打印详细过程
    :return: 包含所有结果的字典
    """
    # 确保模型字段完整
    model = normalize_model(dict(model))

    results = {}

    # ---- Step 0: 展示原始模型 ----
    if verbose:
        print_model(model, title="原始线性规划模型")

    # ---- Step 1: 构建对偶问题 ----
    dual_model = build_dual_model(model, obj_index=obj_index)
    results["dual_model"] = dual_model
    if verbose:
        print_dual_model(dual_model, title="对偶问题模型 (自动构建)")

    # ---- Step 2: 转化为标准型 ----
    std_model = transform_to_standard_form(model, obj_index=obj_index)
    results["standard_model"] = std_model
    if verbose:
        print_standard_model(std_model, title="标准型模型 (松弛/剩余/人工变量已添加)")

    # ---- Step 3: 两阶段单纯形法求解 ----
    if verbose:
        print("\n" + "=" * 60)
        print("  开始两阶段单纯形法求解")
        print("=" * 60)

    solve_result = solve_simplex_two_phase(std_model)
    results["solve_result"] = solve_result
    if verbose:
        print_solve_result(solve_result, model)

    # ---- Step 4: 灵敏度分析 ----
    if solve_result["status"] == "Optimal":
        sensitivity_result = analyze_sensitivity(std_model, solve_result)
        results["sensitivity"] = sensitivity_result
        if verbose:
            print_sensitivity(sensitivity_result, model)

    # ---- Step 5 (可选): 求解对偶问题 ----
    if solve_dual:
        if verbose:
            print("\n" + "=" * 60)
            print("  [附加] 对偶问题求解")
            print("=" * 60)

        dual_std = transform_to_standard_form(dual_model, obj_index=0)
        if verbose:
            print_standard_model(dual_std, title="对偶问题标准型")

        dual_solve = solve_simplex_two_phase(dual_std)
        results["dual_solve_result"] = dual_solve
        if verbose:
            print_solve_result(dual_solve, dual_model)

        if dual_solve["status"] == "Optimal":
            dual_sens = analyze_sensitivity(dual_std, dual_solve)
            results["dual_sensitivity"] = dual_sens
            if verbose:
                print_sensitivity(dual_sens, dual_model)

    return results


# ==================================================================
# Part 10: 命令行入口 (Main)
# ==================================================================

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="运筹与优化 - 线性规划与整数规划综合求解器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python OR_Solver3.py                      # 使用默认生产模型
  python OR_Solver3.py --excel 模型.xlsx     # 从 Excel 读取
  python OR_Solver3.py --sample 1            # 使用 SampleModel1 (六变量多目标)
  python OR_Solver3.py --sample 2            # 使用 SampleModel2 (混合约束)
  python OR_Solver3.py --sample 3            # 使用整数规划示例
  python OR_Solver3.py --solve-dual          # 同时求解对偶问题
        """
    )
    parser.add_argument("--excel", type=str, default=None,
                        help="从指定 Excel 文件读取模型")
    parser.add_argument("--sample", type=int, default=0,
                        choices=[0, 1, 2, 3],
                        help="使用内置示例: 0=生产模型(默认), 1=六变量多目标, 2=混合约束, 3=整数规划")
    parser.add_argument("--solve-dual", action="store_true",
                        help="同时构建并求解对偶问题")
    parser.add_argument("--obj-index", type=int, default=0,
                        help="使用的目标函数索引 (默认 0)")

    args = parser.parse_args()

    # 选择数据来源
    if args.excel:
        try:
            model = load_lp_model_from_excel(args.excel)
            print(f"[INFO] 已从 Excel 文件加载模型: {args.excel}")
        except FileNotFoundError:
            print(f"[ERROR] 找不到文件: {args.excel}")
            sys.exit(1)
        except Exception as e:
            print(f"[ERROR] 读取 Excel 失败: {e}")
            sys.exit(1)
    elif args.sample == 1:
        model = get_sample_model_1()
        print("[INFO] 使用内置示例: SampleModel1 (六变量多目标生产模型)")
    elif args.sample == 2:
        model = get_sample_model_2()
        print("[INFO] 使用内置示例: SampleModel2 (混合约束: <=, >=, ==)")
    elif args.sample == 3:
        model = get_ilp_sample_model()
        print("[INFO] 使用内置示例: 整数规划示例 (分支定界法)")
    else:
        model = get_production_model()
        print("[INFO] 使用内置示例: 生产模型 (max 3x1+5x2)")

    # 确保模型字段完整
    model = normalize_model(dict(model))

    # 自动检测整数变量：若模型中存在"整型"变量，自动启用分支定界法
    has_integer_vars = any(
        "整型" in model["var_types"].get(v, "") for v in model["variables"]
    )

    if args.sample == 3 or has_integer_vars:
        # 分支定界法求解整数规划
        if has_integer_vars and args.sample != 3:
            int_vars = [v for v in model["variables"]
                        if "整型" in model["var_types"].get(v, "")]
            print(f"[INFO] 检测到整型变量: {', '.join(int_vars)}，自动启用分支定界法")

        print("\n" + "=" * 60)
        print("  分支定界法 - 整数规划求解")
        print("=" * 60)
        print_model(model, title="原始整数规划模型")

        result = solve_branch_and_bound(model)
        print_ilp_result(result, model)

        # 2 变量时自动绘制分支定界图
        if len(model["variables"]) == 2 and _HAS_MATPLOTLIB:
            plot_branch_and_bound_2d(model, result.get("bb_tree", []), result)
        elif len(model["variables"]) == 2 and not _HAS_MATPLOTLIB:
            print("[提示] 安装 matplotlib 可自动绘制分支定界图")

        # 最终摘要
        print("\n" + "#" * 60)
        print("#  求解完成摘要")
        print("#" * 60)
        if result.get("status") == "Optimal":
            sense = model["objectives"][0]["sense"]
            label = "最大值" if sense == "max" else "最小值"
            sol_str = ", ".join(f"{k}={_fmt(v)}" for k, v in result["variables"].items())
            print(f"#  状态: 最优 (整数解)")
            print(f"#  {label}: {_fmt(result['objective_value'])}")
            print(f"#  解:   {sol_str}")
        else:
            print("#  状态: 无可行整数解")
        print("#" * 60)
    else:
        # LP 完整求解流水线
        results = solve_lp(
            model,
            obj_index=args.obj_index,
            solve_dual=args.solve_dual,
            verbose=True
        )

        # 最终摘要
        sr = results["solve_result"]
        print("\n" + "#" * 60)
        print("#  求解完成摘要")
        print("#" * 60)
        if sr["status"] == "Optimal":
            sense = model["objectives"][args.obj_index]["sense"]
            label = "最大值" if sense == "max" else "最小值"
            sol_str = ", ".join(f"{k}={_fmt(v)}" for k, v in sr["solution"].items())
            print(f"#  状态: 最优")
            print(f"#  {label}: {_fmt(sr['optimal_value'])}")
            print(f"#  解:   {sol_str}")
            if "sensitivity" in results:
                ra = results["sensitivity"]["resource_analysis"]
                sp_str = ", ".join(_fmt(r["shadow_price"]) for r in ra)
                print(f"#  影子价格: [{sp_str}]")
        else:
            print(f"#  状态: {sr['status']}")
            if "message" in sr:
                print(f"#  说明: {sr['message']}")
        print("#" * 60)


if __name__ == "__main__":
    main()
