# Models 
A model is just a set of **weights**, which are input for matrixes used in transformers, which is loaded onto a GPU.

We interact with models using text prompts, and in it's most basic form, models are structured as three transformers - 

text_encoder --> main_transformer --> VAE (Variational Autoencoder)

The *text_encoder* is a small model for transforming prompt text into internal representation.

The main transformer is the big model that does the actual work.

The *VAE* is another small model that transforms internal representation into understandable output.

## LTX-2 


## Qwen Image