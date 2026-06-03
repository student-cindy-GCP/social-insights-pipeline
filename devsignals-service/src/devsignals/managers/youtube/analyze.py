import os
import yaml
import vertexai
from vertexai.generative_models import GenerativeModel

# Initialize Vertex AI
vertexai.init(
    project="daui-storage",
    location="us-central1"
)

# Get the directory of the current script
script_dir = os.path.dirname(os.path.abspath(__file__))

# Build path to config file
prompt_path = os.path.join(script_dir, 'classifier.yaml')

with open(prompt_path, 'r') as file:
    config = yaml.safe_load(file)

classifier_prompt = str(config['prompt'])
target = '''
Unlock the full power of LiteLLM in this deep dive! In this episode, I'll show you how to use multiple LLMs beyond just Google ...
'''
target_2 = '''
Google enters the computer-using-agent game with Gemini 2.5 Computer Use: a model that clicks, types, scrolls—controlling real ...
'''

target_3 = '''
Tired of the digital drudgery of manual layout creation? Imagine a world where web pages grow themselves, allowing your team to ...
'''

target_4 = '''
Beyang Liu (CTO Sourcegraph) - As co-founder of Sourcegraph, Beyang built one of the first modern code search engines and ...
'''

classifier_prompt = classifier_prompt.format(text_content=f"{target_4}")  
print(classifier_prompt)

# Create model
model = GenerativeModel("gemini-2.5-pro")


# Generate content
response = model.generate_content(f"{classifier_prompt}")

# Print response
print(response.text)