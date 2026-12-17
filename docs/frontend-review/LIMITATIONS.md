# Remaining limitations

- **Data grids.** `st.dataframe` draws on a canvas (Glide Data Grid). Its font, tabular numerals
  and cell focus can't be styled by the app, so tables look slightly different from the rest of
  the type system.
- **Reduced motion takes effect from the second page load.** Python can't read the browser
  preference until the cookie exists. The first load is safe because a missing cookie counts as
  "reduce", but people with no preference see no chart tween until they reload or navigate.
- **Sidebar width.** It stays at Streamlit's default. Changing it needs an unsupported selector.
- **Python 3.14.** Streamlit Community Cloud runs 3.14. Everything here was tested
  locally on 3.10 only.
- **Browser timing noise.** On this laptop, identical page loads vary by several seconds, so the
  browser timings in `PERFORMANCE.md` are indicative only. Server-side times are the reliable
  comparison.
- **Hover tooltips.** Plotly tooltips need a pointer. Values are also labelled on most charts or
  given in nearby tables, but not every chart has a keyboard equivalent.
- **Not deployed.** These changes are committed locally only. The live site has not been updated.
- **Out of scope here.** The Indian-player classification does not mark some known Indian players as
  Indian (for example Kumble, Ganguly, Laxman). The brief said not to change the
  classification in this task; it is still an open decision.
