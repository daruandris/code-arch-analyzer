namespace MyCompany.Models;
public interface IEntity { int Id { get; } }
public record ModelBase(int Id);
