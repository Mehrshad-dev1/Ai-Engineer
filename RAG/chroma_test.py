from chroma_db import chroma_client , chroma_function , collection_name

# اتصال به کالکشن
collection = chroma_client.get_or_create_collection(name="collection_name", embedding_function=chroma_function)

# گرفتن تمام داده‌ها (محتوا، متادیتا و IDها)
all_data = collection.get()


print(f" number of records {len(all_data['ids'])}")

for i in range(min(5, len(all_data['ids']))):
    print(f"\nID: {all_data['ids'][i]}")
    print(f"Metadata: {all_data['metadatas'][i]}")
    print(f"Content: {all_data['documents'][i][:100]}...") 
