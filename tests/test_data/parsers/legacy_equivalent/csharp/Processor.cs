using MyCompany.Models;
namespace MyCompany.Services;
public abstract class BaseProcessor { public abstract void Process(int value); }
public class DataProcessor : BaseProcessor, IEntity { public int Id { get; private set; } = 1; public void Process() { Process(1); var id = Id; } public override void Process(int value) { Id = value; } }
