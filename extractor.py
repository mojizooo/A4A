import pandas as pd
import os


def load_table(file_path):
    ext = os.path.splitext(file_path)[1].lower()

    if ext in ('.xlsx', '.xls'):
        return pd.read_excel(file_path, header=None, engine='openpyxl')

    if ext in ('.csv', '.txt'):
        # For CSV-like files, allow pandas to infer encoding/format as usual.
        return pd.read_csv(file_path, header=None)

    raise ValueError(f"不支持的文件类型: {ext}，仅支持 .xlsx/.xls/.csv/.txt")

def split_horizontal_tables(file_path, output_folder):
    # 确保输出文件夹存在
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"未找到输入文件: {file_path}")

    print(f"正在读取文件: {file_path} ...")
    # header=None 让 pandas 不要把第一行当作表头，方便我们通过行号精确定位
    df = load_table(file_path)

    # 根据你上传的片段，第3行（Python索引为2）是各个子表的独立标题：
    # 例如："罗丹明B（改变浓度）", "香豆素6（改变浓度）" 等
    title_row_index = 2
    
    # 提取这一行的数据
    title_row = df.iloc[title_row_index]

    # 找出所有非空单元格的列索引（即每一个子表开始的列号）
    # 去除 NaN 和 空字符串
    start_cols = []
    for col_idx, value in title_row.items():
        if pd.notna(value) and str(value).strip() != '':
            start_cols.append(col_idx)

    print(f"检测到 {len(start_cols)} 个并列的子表。")

    # 遍历每个起始列，进行“垂直切割”
    for i in range(len(start_cols)):
        start_col = start_cols[i]
        
        # 确定当前子表的结束列（下一个子表的起始列的前一列，如果是最后一个子表，则切到最后）
        if i + 1 < len(start_cols):
            end_col = start_cols[i + 1]
        else:
            end_col = df.shape[1] 
            
        # 切片：提取这个子表的所有行和对应的列
        sub_df = df.iloc[:, start_col:end_col].copy()
        
        # 获取子表名称，并过滤掉不能做文件名的特殊字符
        raw_name = str(title_row[start_col]).strip()
        safe_name = "".join([c for c in raw_name if c not in r'\/:*?"<>|'])
        
        # --- 数据清洗步骤 ---
        # 1. 删掉完全为空的行和完全为空的列（因为并列表之间可能存在空列作为分隔符）
        #sub_df = sub_df.dropna(how='all', axis=0).dropna(how='all', axis=1)
        
        # 2. 重新设置表头（假设标题行的下一行，即第4行，是真实的列名，如“波长”, “吸光度”）
        header_row_index = title_row_index + 1 
        if len(sub_df) > header_row_index:
            # 将第4行的内容设置为列名
            sub_df.columns = df.iloc[header_row_index, start_col:start_col+sub_df.shape[1]].values
            # 删掉表头及表头以上的说明行，只保留纯数据
            sub_df = sub_df.iloc[(header_row_index + 1):]
        
        # 3. 保存为 CSV
        output_file = os.path.join(output_folder, f"{safe_name}.csv")
        sub_df.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"已生成: {output_file}")

# 执行拆分
file_to_process = 'total.xlsx' # 替换为你的文件路径
output_dir = 'splited-data'
split_horizontal_tables(file_to_process, output_dir)
print("所有并列子表提取完毕！")