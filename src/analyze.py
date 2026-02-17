import pandas as pd
import os
import re
import matplotlib.pyplot as plt
import seaborn as sns

def ensure_csv_exists(csv_path, excel_path):
    if not os.path.exists(csv_path):
        if os.path.exists(excel_path):
            print(f"Converting {excel_path} to {csv_path}...")
            try:
                df = pd.read_excel(excel_path)
                df.to_csv(csv_path, index=False)
                print("Conversion successful.")
            except Exception as e:
                print(f"Error converting Excel to CSV: {e}")
                exit(1)
        else:
            print(f"Error: {csv_path} does not exist and {excel_path} not found.")
            exit(1)

def parse_columns(df):
    """
    Parses columns to extract course information.
    Returns a dict mapping column name to info:
    {
        'col_name': {
            'type': 'CORE' or 'ELECTIVE',
            'category': 'Most'/'Neutral'/'Least'/'DidNotTake',
            'course': 'Course Name'
        }
    }
    """
    col_info = {}
    for col in df.columns:
        if 'Rank' in col and 'ACC' in col:
            # Regex to extract category and course
            # Format: ... - Ranks - [Category] - [Course] - Rank
            match = re.search(r'- Ranks - (.*?) - (.*?) - Rank', col)
            if match:
                category_raw = match.group(1)
                course = match.group(2)

                # Determine Question Type
                q_type = 'UNKNOWN'
                if 'MAcc CORE courses' in col:
                    q_type = 'CORE'
                elif 'MAcc Elective courses' in col:
                    q_type = 'ELECTIVE'

                # Determine Category
                category = 'UNKNOWN'
                if 'Most Beneficial' in category_raw:
                    category = 'Most'
                elif 'Neutral' in category_raw:
                    category = 'Neutral'
                elif 'Least Beneficial' in category_raw:
                    category = 'Least'
                elif 'Did not take' in category_raw:
                    category = 'DidNotTake'

                if q_type != 'UNKNOWN' and category != 'UNKNOWN':
                    col_info[col] = {
                        'type': q_type,
                        'category': category,
                        'course': course
                    }
    return col_info

def calculate_ranks(df, col_info):
    course_ranks = {} # {course_name: [list of global ranks]}

    # Iterate over each student (row)
    for idx, row in df.iterrows():
        # We need to process CORE and ELECTIVE separately for each student

        # 1. Identify valid columns for this student
        student_cols = []
        for col, info in col_info.items():
            val = row[col]
            if pd.notna(val):
                student_cols.append({
                    'col': col,
                    'val': float(val),
                    **info
                })

        # 2. Group by Question Type
        by_type = {'CORE': [], 'ELECTIVE': []}
        for item in student_cols:
            if item['type'] in by_type:
                by_type[item['type']].append(item)

        # 3. Calculate Global Ranks for each type
        for q_type, items in by_type.items():
            if not items:
                continue

            # Count items in each category
            count_most = sum(1 for x in items if x['category'] == 'Most')
            count_neutral = sum(1 for x in items if x['category'] == 'Neutral')
            count_least = sum(1 for x in items if x['category'] == 'Least')

            for item in items:
                category = item['category']
                rank = item['val']
                course = item['course']

                global_rank = None

                if category == 'DidNotTake':
                    continue
                elif category == 'Most':
                    global_rank = rank
                elif category == 'Neutral':
                    global_rank = count_most + rank
                elif category == 'Least':
                    # Rank 1 in Least is "Worst", so it gets the highest number
                    # Order: Most -> Neutral -> Least(N..1) or Least(1..N)?
                    # Assumption: Least Rank 1 is Worst.
                    # So global rank should be high.
                    # Base = count_most + count_neutral
                    # If rank=1, global = base + count_least
                    # If rank=count_least, global = base + 1
                    global_rank = count_most + count_neutral + (count_least - rank + 1)

                if global_rank is not None:
                    if course not in course_ranks:
                        course_ranks[course] = []
                    course_ranks[course].append(global_rank)

    return course_ranks

def main():
    csv_path = 'data/data.csv'
    excel_path = 'data/data./Grad Program Exit Survey Data.xlsx'
    output_dir = 'outputs'
    output_chart = os.path.join(output_dir, 'rank_order.png')

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    ensure_csv_exists(csv_path, excel_path)

    print(f"Reading {csv_path}...")
    # Skip the metadata row (row 0 implies skip_rows=range(1,2) or header=0 and drop 0?)
    # inspect_excel.py output showed row 0 is metadata.
    # pd.read_csv usually takes first row as header.
    # So the metadata row is index 0.
    df = pd.read_csv(csv_path)
    df = df.drop(0)

    print("Parsing columns...")
    col_info = parse_columns(df)
    print(f"Identified {len(col_info)} relevant columns.")

    print("Calculating ranks...")
    course_ranks = calculate_ranks(df, col_info)

    # Calculate average rank
    avg_ranks = []
    for course, ranks in course_ranks.items():
        avg = sum(ranks) / len(ranks)
        avg_ranks.append({
            'course': course,
            'avg_rank': avg,
            'count': len(ranks)
        })

    # Sort
    avg_ranks.sort(key=lambda x: x['avg_rank'])

    print("\nCourse Ranking (Lower is Better):")
    for idx, item in enumerate(avg_ranks, 1):
        print(f"{idx}. {item['course']}: {item['avg_rank']:.2f} (n={item['count']})")

    # Generate Chart
    print("\nGenerating chart...")
    plt.figure(figsize=(10, 8))

    # Prepare data for plotting
    plot_data = pd.DataFrame(avg_ranks)

    sns.barplot(x='avg_rank', y='course', data=plot_data, hue='course', legend=False, palette='viridis')
    plt.title('Average Course Rank (Lower is Better)')
    plt.xlabel('Average Rank')
    plt.ylabel('Course')
    plt.tight_layout()

    plt.savefig(output_chart)
    print(f"Chart saved to {output_chart}")

if __name__ == "__main__":
    main()
