I now want to write a new skill. It should be called build-master-md, that builds a mark down file for an AI agent that gives him a knowledge graph like overview over the state of the entire project. It should organize the entire project, such that the Agent knows where to look for what, it should basically be the best possible markdown file such that an agent that reads it can answer any question about model, solution procedure, mechanisms, and potentially other resources that are in the working directory. 

It is important that this file itself is not massive, but captures core concepts well enough, organized in a graph like fashion that links to the resources, that on prompt can then be read by the agent to answer questions. It should something that optimizes both efficient token use and accurate answering about the project, and helping the user with having an overview over the entire project.

since this will be the claude.md file that for example claude reads upon every prompt, it should be both efficient but also inform what is going on. I personally think that the graph like organisation should work really well for such a complex setup where we have meta logic (model, solution, mechanisms) and then complex logic with in the individual parts (different files of an algorithm, different blocks of the model, etc.) 


