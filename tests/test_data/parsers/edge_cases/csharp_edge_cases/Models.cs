namespace MyCompany.Models;

public delegate void LogHandler(string message);

public interface IEntity {
    int Id { get; }
}

public record User(int Id, string Name) : IEntity;

public struct Point {
    public int X;
    public int Y;
}
