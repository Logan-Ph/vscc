import streamlit as st
import pandas as pd

# Set page config
st.set_page_config(page_title="VSCC Data Explorer", layout="wide")

# Title
st.title("VSCC Data Explorer")

# Sidebar - View Selection
view_mode = st.sidebar.radio("Select View", ["Sales & Product Analysis", "Supplier Intelligence"])

# 1. Load Data
@st.cache_data
def load_data():
    try:
        # Sales & Product Data
        df_hist = pd.read_csv('Port25-Historical.csv', sep=';', decimal=',', thousands='.')
        df_pot = pd.read_csv('Dev26-Potential.csv', sep=';', decimal=',', thousands='.')
        df_prod = pd.read_csv('Product-Master.csv', sep=';', decimal=',', thousands='.')
        
        # Supplier Data
        df_supp = pd.read_csv('Supplier-Master.csv', sep=';', decimal=',', thousands='.')
        df_mat = pd.read_csv('Supplier-Material.csv', sep=';', decimal=',', thousands='.')
        
        # --- Process Sales Data ---
        df_hist['Data_Source'] = 'Historical 2025'
        df_pot['Data_Source'] = 'Potential 2026'
        
        df_pot = df_pot.rename(columns={
            'New_SKU': 'SKU',
            'ShipTo_CountryCode': 'CountryCode',
            'FCST_2026_Units': 'Units',
            'Expected_NetSales_USD': 'Revenue_USD',
            'New_Product_Line': 'Product_Family'
        })
        
        df_hist = df_hist.rename(columns={
            'SalesUnits': 'Units',
            'Sales_USD': 'Revenue_USD'
        })
        
        df_sales_combined = pd.concat([df_hist, df_pot], axis=0, ignore_index=True)
        df_sales_final = pd.merge(df_sales_combined, df_prod, on='SKU', how='left', suffixes=('', '_ProdMaster'))
        
        # --- Process Supplier Data ---
        # Join Supplier Master with Material Data
        df_supplier_combined = pd.merge(df_mat, df_supp, on='Supplier_ID', how='left')
        
        return df_sales_final, df_supplier_combined
        
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return pd.DataFrame(), pd.DataFrame()

# Helper for Dynamic Multi-Column Filtering
def apply_advanced_filters(df, prefix):
    st.sidebar.markdown("---")
    st.sidebar.subheader("Advanced Filtering")
    
    # User selects which columns they want to filter
    columns_to_filter = st.sidebar.multiselect(
        "Select columns to add specific filters:",
        options=sorted(df.columns),
        key=f"{prefix}_col_select"
    )
    
    for col in columns_to_filter:
        # Determine unique values for this column
        unique_vals = df[col].dropna().unique()
        
        # Heuristic: If < 50 unique values, use multiselect (categorical), else text input (search)
        if len(unique_vals) < 50:
             selected_vals = st.sidebar.multiselect(
                 f"{col}",
                 options=sorted(unique_vals),
                 default=[],
                 key=f"{prefix}_multi_{col}"
             )
             if selected_vals:
                 df = df[df[col].isin(selected_vals)]
        else:
             user_text = st.sidebar.text_input(
                 f"Search in {col}",
                 key=f"{prefix}_text_{col}"
             )
             if user_text:
                 df = df[df[col].astype(str).str.contains(user_text, case=False, na=False)]
                 
    return df

df_sales, df_suppliers = load_data()

if view_mode == "Sales & Product Analysis":
    if not df_sales.empty:
        st.subheader("Sales & Product Data")
        
        # Filters
        st.sidebar.header("Global Filters")
        
        # 1. Quick Search (Global)
        search_term = st.sidebar.text_input("Quick Search (All Columns)", "", key="sales_search")
        
        # 2. Data Source Filter (Always visible as it's a primary dimension)
        data_sources = df_sales['Data_Source'].unique()
        selected_sources = st.sidebar.multiselect("Data Source", data_sources, default=data_sources, key="sales_source_filter")
        
        # Apply Base Filters
        df_filtered = df_sales.copy()
        
        if selected_sources:
            df_filtered = df_filtered[df_filtered['Data_Source'].isin(selected_sources)]
            
        if search_term:
            # Search across all columns
            mask = df_filtered.astype(str).apply(lambda x: x.str.contains(search_term, case=False, na=False)).any(axis=1)
            df_filtered = df_filtered[mask]

        # 3. Apply Advanced Filters (Multiple Columns)
        df_filtered = apply_advanced_filters(df_filtered, "sales")

        # Display
        st.caption(f"Showing {len(df_filtered)} rows")
        st.dataframe(df_filtered, use_container_width=True)
        
        # Metrics
        st.divider()
        col1, col2 = st.columns(2)
        if 'Units' in df_filtered.columns:
            total_units = pd.to_numeric(df_filtered['Units'], errors='coerce').sum()
            col1.metric("Total Units", f"{total_units:,.0f}")
        
        if 'Revenue_USD' in df_filtered.columns:
            total_rev = pd.to_numeric(df_filtered['Revenue_USD'], errors='coerce').sum()
            col2.metric("Total Revenue (USD)", f"${total_rev:,.2f}")
    else:
        st.warning("No Sales data available.")

elif view_mode == "Supplier Intelligence":
    if not df_suppliers.empty:
        st.subheader("Supplier & Material Data")
        
        # Filters
        st.sidebar.header("Global Filters")
        search_term = st.sidebar.text_input("Quick Search (All Columns)", "", key="supp_search")
        
        # Apply Base Filters
        df_filtered = df_suppliers.copy()

        if search_term:
            # Search across all columns
            mask = df_filtered.astype(str).apply(lambda x: x.str.contains(search_term, case=False, na=False)).any(axis=1)
            df_filtered = df_filtered[mask]
            
        # 3. Apply Advanced Filters (Multiple Columns)
        df_filtered = apply_advanced_filters(df_filtered, "supp")

        # Display
        st.caption(f"Showing {len(df_filtered)} rows")
        st.dataframe(df_filtered, use_container_width=True)
        
        # Metrics
        st.divider()
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Suppliers", df_filtered['Supplier_ID'].nunique())
        col2.metric("Total Materials", df_filtered['Material_Code'].nunique())
        
        if 'Unit_Price' in df_filtered.columns:
             avg_price = pd.to_numeric(df_filtered['Unit_Price'], errors='coerce').mean()
             col3.metric("Avg Material Unit Price", f"${avg_price:,.2f}")

    else:
        st.warning("No Supplier data available.")
