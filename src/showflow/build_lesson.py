"""Verified CSV lesson for the Streamlit learn-by-building example."""
from copy import deepcopy


def csv_steps(scenes):
    load, chart, run, result = deepcopy(scenes)
    def edit(start, final, caption, sources):
        return dict(surface='editor', action='hover',
                    target=f".monaco-editor .view-line:has-text('{start}')",
                    highlight=start, replace_with=final, caption=caption, sources=sources,
                    adaptation="Complete one line of the verified app and check the saved bytes.",
                    park_after=False, stage='build', sync='scene')

    return [
        dict(load,target=".monaco-editor .view-line:has-text('import streamlit')",
             contains='import streamlit',highlight='import streamlit as st',stage=['context','prerequisites'],
             sources=['chart','read','editor'],caption='Open app.py with Streamlit, pandas and visits.csv ready.',
             narration="Which day brought the most visitors? Open the starter file in VS Code. "
                       "You'll need pandas and Streamlit installed, and the visits file beside your app."),
        dict(edit('# Load visits','visits = pd.read_csv("visits.csv")',
                  'Read the daily visits file with pandas.', ['read','editor']),stage=['why','build'],
             narration="The numbers are hard to compare in a file. Read the CSV into a table called visits, "
                       "so we can turn each row into a bar."),
        dict(edit('# Add title','st.title("Daily visits")','Give the page a title.', ['title','editor']),
             narration="Give the page a title, Daily visits. The letters S T are our shortcut for Streamlit."),
        dict(edit('# Draw chart','st.bar_chart(','Start a bar chart with the visits table.', ['chart','editor']),
             narration="Now start a bar chart. The starter file already has the table and the column settings on the next line."),
        dict(chart,target=".monaco-editor .view-line:has-text('x=')", highlight='x="Day"',
             stage='build',park_after=False,caption='Put Day on the horizontal axis.',
             narration="Use Day to label the bars along the bottom, and Visits to set the height of each bar. Take a moment to match those two column names in your code.",
             cues=['Day','Visits']),
        dict(chart,target=".monaco-editor .view-line:has-text('x=')", highlight='y="Visits"',
             stage='build',park_after=False,caption='Use Visits for the bar heights.'),
        dict(run,stage='run',sync='scene',
             narration="In the terminal, run the app with Streamlit. Press Enter, then open the local address it prints."),
        dict(result,action='show',target='.mark-rect.role-mark',tooltip=None,stage='prediction',
             caption='Which day has the tallest bar?',narration="Look at the five bars. Which day would you pick?"),
        dict(result,stage='result',sync="settled",
             narration="Thursday leads with two hundred and forty two visits. The tooltip gives us the exact count."),
    ]
