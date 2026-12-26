"""Exercise default totals, all four filters, drill-down, chat and reset."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
a=AppTest.from_file(str(Path(__file__).with_name('app.py').resolve()),default_timeout=60).run()
assert not a.exception
assert a.metric[0].value=='173,726'
a.selectbox(key='band').select('Night').run()
assert a.metric[0].value=='29,343' and a.metric[3].value=='−₹21.52'
a.selectbox(key='city').select('Hyderabad').run()
assert a.metric[3].value=='−₹52.14'
a.selectbox(key='arm').select('free_delivery').run()
a.selectbox(key='wk').select_index(1).run()
assert not a.exception and len(a.selectbox(key='store').options)==4
a.selectbox(key='store').select_index(1).run()
a.chat_input[0].set_value('Show orders by city').run()
assert not a.exception
assert a.dataframe[-2].value.Orders.sum()==int(a.metric[0].value.replace(',',''))
a.button[0].click().run()
assert not a.exception and a.metric[0].value=='173,726'
print('Dashboard smoke tests passed.')
a.chat_input[0].set_value('Which city has the worst night margin?').run()
assert a.dataframe[-2].value.iloc[0].City == 'Hyderabad'
a.chat_input[0].set_value('What is the night repeat rate?').run()
assert '85.72%' in a.chat_message[-1].markdown[0].value
a.selectbox(key='city').select('Mumbai').run()
a.selectbox(key='wk').select_index(8).run()
assert not a.exception
for k in ['Day','Night','All']:
    a.selectbox(key='band').select(k).run()
    assert not a.exception, a.exception
assert len(a.code)==12
print('Verified chat, last week, band changes, SQL report access.')
