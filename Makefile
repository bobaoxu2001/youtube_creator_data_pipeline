.PHONY: setup run dashboard

setup:
	./setup.sh

run:
	./run_pipeline.sh

dashboard:
	streamlit run dashboard/app.py
