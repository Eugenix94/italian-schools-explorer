import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Monkey-patch launch to prevent actual server start
import gradio as gr
original_launch = gr.Blocks.launch
gr.Blocks.launch = lambda self, **kw: print("Launch intercepted")

try:
    # Execute the app module
    exec(compile(open('space/app.py', encoding='utf-8').read(), 'space/app.py', 'exec'))
    print("SUCCESS: App built without errors")
except Exception as e:
    print(f"FAILURE: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
finally:
    gr.Blocks.launch = original_launch
